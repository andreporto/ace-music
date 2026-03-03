"""CLI entry point for ace-music."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from workflow_ace_step.config import WorkflowConfig
from workflow_ace_step.lyrics_formatter import LyricsFormatter
from workflow_ace_step.models import GenerationRequest
from workflow_ace_step.output_manager import OutputManager
from workflow_ace_step.prompt_builder import PromptBuilder
from workflow_ace_step.reference_library import ReferenceLibrary
from workflow_ace_step.voice_validator import VoiceValidator

app = typer.Typer(name="ace-music", help="Automacao local de geracao musical com ACE-Step 1.5.")
server_app = typer.Typer(help="Manage ACE-Step server.")
references_app = typer.Typer(help="Manage mastering reference library.")
config_app = typer.Typer(help="View and manage configuration.")

app.add_typer(server_app, name="server")
app.add_typer(references_app, name="references")
app.add_typer(config_app, name="config")

console = Console()


@app.command()
def generate(
    style: Optional[str] = typer.Option(None, "--style", "-s", help="Music style description"),
    lyrics: Optional[Path] = typer.Option(
        None, "--lyrics", "-l", help="Path to lyrics file (.txt)"
    ),
    voice: Optional[Path] = typer.Option(
        None, "--voice", "-v", help="Path to voice sample (.wav/.flac)"
    ),
    reference: Optional[Path] = typer.Option(
        None, "--reference", "-r", help="Override mastering reference"
    ),
    stems: bool = typer.Option(False, "--stems", help="Enable stem separation for vocal boost"),
    variations: int = typer.Option(
        3, "--variations", "-n", help="Number of variations to generate"
    ),
    output_dir: Optional[Path] = typer.Option(
        None, "--output-dir", "-o", help="Custom output directory"
    ),
    verbose: bool = typer.Option(False, "--verbose", help="Show detailed output"),
):
    """Generate music with ACE-Step 1.5."""
    config = WorkflowConfig.from_env()

    # Interactive mode: prompt for missing inputs
    if style is None:
        style = typer.prompt("Music style description")
    if voice is None:
        voice_input = typer.prompt("Path to voice sample (.wav/.flac)")
        voice = Path(voice_input)
    if lyrics is None:
        lyrics_input = typer.prompt(
            "Path to lyrics file (.txt) or paste lyrics (end with empty line)",
            default="",
        )
        if lyrics_input and Path(lyrics_input).exists():
            lyrics = Path(lyrics_input)

    # Validate voice
    validator = VoiceValidator()
    voice_result = validator.validate(voice)
    if not voice_result.is_valid:
        for err in voice_result.errors:
            console.print(f"[red]Error:[/red] {err}")
        raise typer.Exit(1)
    for warn in voice_result.warnings:
        console.print(f"[yellow]Warning:[/yellow] {warn}")

    # Preprocess voice
    voice = validator.preprocess(voice)

    # Load and format lyrics
    formatter = LyricsFormatter()
    if lyrics and lyrics.exists():
        raw_lyrics = lyrics.read_text()
    elif lyrics:
        console.print(f"[red]Lyrics file not found:[/red] {lyrics}")
        raise typer.Exit(1)
    else:
        raw_lyrics = ""

    formatted = formatter.format(raw_lyrics)
    for warn in formatted.warnings:
        console.print(f"[yellow]Lyrics:[/yellow] {warn}")

    if formatted.formatted_text:
        validation = formatter.validate(formatted.formatted_text)
        if not validation.is_valid:
            for err in validation.errors:
                console.print(f"[yellow]Lyrics warning:[/yellow] {err}")

    console.print(f"[green]Formatted lyrics:[/green] {len(formatted.sections)} sections detected")

    # Build request
    request = GenerationRequest(
        style_description=style,
        formatted_lyrics=formatted.formatted_text,
        voice_sample_path=voice,
        reference_audio_path=reference,
        num_variations=variations,
        enable_stems=stems,
    )

    # Build payloads
    builder = PromptBuilder(lm_batch_chunk_size=config.lm_batch_chunk_size)
    payloads = builder.build_payloads(request)

    # Run generation
    asyncio.run(
        _run_generation(config, request, payloads, style, formatted, voice, stems, output_dir)
    )


async def _run_generation(config, request, payloads, style, formatted, voice, stems, output_dir):
    """Async generation and mastering pipeline."""
    from workflow_ace_step.ace_client import ACEClient
    from workflow_ace_step.mastering import MasteringPipeline

    # Setup output
    out_dir = output_dir or config.output_dir
    output_mgr = OutputManager(output_dir=out_dir)
    project_name = style[:30].strip() if style else "untitled"
    session = output_mgr.create_session(project_name)

    # Connect to server
    client = ACEClient(
        base_url=config.base_url,
        api_key=config.acestep_api_key,
        timeout=float(config.generation_timeout_s),
    )

    try:
        status = await client.health_check()
        if not status.is_running:
            console.print("[red]ACE-Step server is not running.[/red]")
            console.print("Start it with: ace-music server start")
            raise typer.Exit(1)

        console.print(f"[green]Server OK[/green] ({config.base_url})")

        # Generate variations
        gen_results = []
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            for i, payload in enumerate(payloads):
                seed = payload["seeds"][0]
                task = progress.add_task(
                    f"Generating variation {i + 1}/{len(payloads)} (seed: {seed})..."
                )
                result = await client.generate(payload)

                # Copy to session raw dir
                import shutil

                dest = session / "raw" / f"variacao_{i + 1}_seed{seed}.flac"
                if result.audio_path.exists():
                    shutil.copy2(result.audio_path, dest)
                    result.audio_path = dest

                gen_results.append(result)
                progress.update(task, completed=True)
                console.print(f"  Variation {i + 1}: {result.generation_time_seconds:.1f}s")

        # Mastering
        ref_lib = ReferenceLibrary(config.reference_library_dir)
        pipeline = MasteringPipeline(reference_library=ref_lib)
        master_results = []

        for i, gen_result in enumerate(gen_results):
            seed = gen_result.seed_used
            output_path = session / "master" / f"master_{i + 1}_seed{seed}.flac"

            master_result = pipeline.master(
                target_path=gen_result.audio_path,
                genre=style,
                output_path=output_path,
                reference_override=request.reference_audio_path,
                enable_stems=stems,
            )

            if master_result:
                master_results.append(master_result)
                console.print(f"  Mastered {i + 1}: {master_result.processing_time_seconds:.1f}s")
            else:
                console.print(f"  [yellow]Skipped mastering {i + 1}: no reference found[/yellow]")

        # Save metadata
        output_mgr.save_metadata(
            session_dir=session,
            project_name=project_name,
            style_description=style,
            lyrics=formatted.formatted_text,
            voice_sample=voice,
            generation_results=gen_results,
            mastering_results=master_results,
            stems_enabled=stems,
        )

        console.print(f"\n[green bold]Output saved to:[/green bold] {session}")

    finally:
        await client.close()


# === Server commands ===


@server_app.command("start")
def server_start():
    """Start the ACE-Step API server."""
    config = WorkflowConfig.from_env()
    from workflow_ace_step.server_manager import ServerManager

    mgr = ServerManager(
        acestep_dir=config.acestep_dir,
        port=config.acestep_port,
        host=config.acestep_host,
        lm_model_path=config.lm_model_path,
        api_key=config.acestep_api_key,
    )

    console.print(f"Starting ACE-Step server on {config.base_url}...")
    success = asyncio.run(mgr.start())
    if success:
        console.print("[green]Server started successfully.[/green]")
    else:
        console.print("[red]Failed to start server.[/red]")
        raise typer.Exit(1)


@server_app.command("stop")
def server_stop():
    """Stop the ACE-Step API server."""
    console.print("Stopping server...")
    console.print("[yellow]Manual stop: find the process and kill it.[/yellow]")
    console.print("  lsof -i :8001 | grep LISTEN")


@server_app.command("status")
def server_status():
    """Check ACE-Step server status."""
    config = WorkflowConfig.from_env()
    from workflow_ace_step.ace_client import ACEClient

    client = ACEClient(base_url=config.base_url)

    async def check():
        status = await client.health_check()
        await client.close()
        return status

    status = asyncio.run(check())
    if status.is_running:
        console.print(f"[green]Server is running[/green] on {config.base_url}")
    else:
        console.print(f"[red]Server is not running[/red] on {config.base_url}")


# === References commands ===


@references_app.command("list")
def references_list():
    """List available mastering references by genre."""
    config = WorkflowConfig.from_env()
    lib = ReferenceLibrary(config.reference_library_dir)
    genres = lib.list_genres()

    if not genres:
        console.print("[yellow]No references found.[/yellow]")
        console.print("Add references with: ace-music references add <genre> <file>")
        return

    table = Table(title="Mastering References")
    table.add_column("Genre", style="cyan")
    table.add_column("Tracks", justify="right")
    for g in genres:
        table.add_row(g["genre"], str(g["count"]))
    console.print(table)


@references_app.command("add")
def references_add(
    genre: str = typer.Argument(..., help="Genre name (e.g., pop, rock, electronic)"),
    file: Path = typer.Argument(..., help="Path to reference audio file"),
):
    """Add a mastering reference track."""
    config = WorkflowConfig.from_env()
    lib = ReferenceLibrary(config.reference_library_dir)

    if not file.exists():
        console.print(f"[red]File not found:[/red] {file}")
        raise typer.Exit(1)

    dest = lib.add_reference(genre, file)
    console.print(f"[green]Added reference:[/green] {dest}")


# === Config commands ===


@config_app.command("show")
def config_show():
    """Show current configuration."""
    config = WorkflowConfig.from_env()

    table = Table(title="Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value")

    table.add_row("ACE-Step directory", str(config.acestep_dir))
    table.add_row("Server address", str(config.base_url))
    table.add_row("LM model", str(config.lm_model_path))
    table.add_row("Default variations", str(config.default_variations))
    table.add_row("Audio format", str(config.default_audio_format))
    table.add_row("References dir", str(config.reference_library_dir))
    table.add_row("Output dir", str(config.output_dir))

    console.print(table)


@config_app.command("init")
def config_init():
    """Initialize configuration files from templates."""
    import shutil

    project_root = Path.cwd()
    env_example = project_root / ".env.example"
    env_file = project_root / ".env"
    toml_example = project_root / "config.toml.example"
    toml_file = project_root / "config.toml"

    if env_example.exists() and not env_file.exists():
        shutil.copy2(env_example, env_file)
        console.print(f"[green]Created:[/green] {env_file}")
    elif env_file.exists():
        console.print(f"[yellow]Already exists:[/yellow] {env_file}")

    if toml_example.exists() and not toml_file.exists():
        shutil.copy2(toml_example, toml_file)
        console.print(f"[green]Created:[/green] {toml_file}")
    elif toml_file.exists():
        console.print(f"[yellow]Already exists:[/yellow] {toml_file}")

    console.print("\nEdit .env and config.toml with your settings.")
    console.print("Set ACESTEP_DIR to your ACE-Step-1.5 clone path.")
