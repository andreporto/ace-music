# PRD: Automacao Local de Geracao Musical com ACE-Step 1.5

## Document de Requisitos do Produto (PRD)

**Projeto:** workflow-ace-step
**Plataforma-alvo:** MacBook M4, 32GB memoria unificada, macOS
**Data:** 2026-03-02
**Versao:** 1.0

---

## 1. Visao Geral

### 1.1 Problema

Produtores musicais independentes dependem de plataformas SaaS proprietarias (Suno, Udio) para gerar musica com IA. Isso implica custos recorrentes, dependencia de internet, limites de uso, e incerteza juridica sobre licenciamento dos outputs. O processo manual de gerar, ajustar prompts, exportar e masterizar envolve multiplas ferramentas desconectadas.

### 1.2 Solucao

Um pipeline CLI automatizado 100% local que recebe 3 inputs minimos (estilo musical, letra, amostra de voz) e orquestra de forma autonoma: expansao inteligente de prompts via LLM 4B, geracao de 3 variacoes musicais via ACE-Step 1.5 com transferencia zero-shot de timbre vocal, e masterizacao comercial via Matchering 2.0 com biblioteca de referencias por genero -- tudo executado no MacBook M4 sem internet apos setup inicial.

### 1.3 Principios de Design

1. **Zero-friction**: O usuario fornece apenas o minimo necessario; o sistema infere o resto
2. **Local-first**: Nenhuma dependencia de servicos externos apos instalacao
3. **Qualidade comercial**: Output masterizado pronto para distribuicao em plataformas de streaming
4. **Iteracao rapida**: 3 variacoes por geracao para maximizar chances de resultado satisfatorio
5. **Progressividade**: Features avancadas (stems, ducking) ativadas por flags opcionais

---

## 2. Arquitetura do Sistema

### 2.1 Diagrama de Componentes

```
+------------------------------------------------------------------+
|                        CLI (automacao.py)                         |
|  [Input Parser] -> [Lyrics Formatter] -> [Prompt Builder]        |
+------------------------------------------------------------------+
         |                                          |
         v                                          v
+-------------------+                   +------------------------+
| ACE-Step API      |                   | Gerenciador de Config  |
| (localhost:8001)  |                   | (.env + config.toml)   |
| - LLM 4B         |                   +------------------------+
| - DiT             |
| - DCAE            |
+-------------------+
         |
         v (3x FLAC files)
+------------------------------------------------------------------+
|                   Pipeline de Pos-Processamento                   |
|  [Selector] -> [Demucs?] -> [Stem Boost?] -> [Matchering 2.0]   |
|                                                   |               |
|                                    +----------------------------+ |
|                                    | Biblioteca de Referencias  | |
|                                    | (por genero)               | |
|                                    +----------------------------+ |
+------------------------------------------------------------------+
         |
         v
+------------------------------------------------------------------+
|                     Output Final                                  |
|  output/<projeto>/<timestamp>/                                    |
|  - variacao_1.flac  variacao_2.flac  variacao_3.flac (brutos)    |
|  - master_1.flac    master_2.flac    master_3.flac   (master)    |
|  - metadata.json (parametros usados)                              |
+------------------------------------------------------------------+
```

### 2.2 Stack Tecnologico

| Camada | Tecnologia | Versao | Justificativa |
|---|---|---|---|
| Runtime | Python | 3.12.x | Unica versao plenamente compativel com ACE-Step + MPS |
| Package Manager | uv | latest | Rapido, resolve dependencias sem conflitos |
| Modelo de Geracao | ACE-Step 1.5 | latest | Modelo fundacional open-source com API REST nativa |
| LLM Interno | acestep-5Hz-lm-4B | 4B params | Maxima qualidade de expansao de prompts (32GB suporta) |
| Acelerador | MPS (Metal) | nativo M4 | Backend Apple Silicon nativo do PyTorch |
| Masterizacao | Matchering 2.0 | >=2.0 | Open-source, masterizacao por referencia, Python nativo |
| Separacao de Stems | Demucs | >=4.0 | MDX-Net, separacao em 4 canais, opcional |
| HTTP Client | httpx | >=0.27 | Async-native, melhor que requests para polling |
| CLI Framework | Typer | >=0.12 | CLI moderna com type hints, auto-complete, help |
| Config | python-dotenv + tomli | --- | .env para servidor, TOML para config do workflow |
| Audio I/O | soundfile + pydub | --- | Leitura/escrita FLAC, manipulacao de stems |

### 2.3 Estrutura de Diretorios do Projeto

```
workflow-ace-step/
├── README.md
├── pyproject.toml                  # Dependencias gerenciadas por uv
├── .env.example                    # Template de variaveis de ambiente
├── .env                            # Variaveis locais (gitignored)
├── config.toml                     # Configuracao padrao do workflow
├── docs/
│   └── plans/
│       └── 2026-03-02-ace-step-automation-prd.md
├── src/
│   └── workflow_ace_step/
│       ├── __init__.py
│       ├── cli.py                  # Entry point CLI (Typer)
│       ├── config.py               # Carregamento e validacao de config
│       ├── models.py               # Dataclasses/Pydantic models
│       ├── lyrics_formatter.py     # Formatacao e validacao de letras
│       ├── prompt_builder.py       # Construcao do payload JSON
│       ├── ace_client.py           # Cliente HTTP para ACE-Step API
│       ├── mastering.py            # Pipeline Matchering + Demucs
│       ├── reference_library.py    # Gerenciamento de referencias por genero
│       ├── server_manager.py       # Inicializacao/health check do servidor
│       └── output_manager.py       # Organizacao de outputs e metadados
├── references/                     # Biblioteca de referencias por genero
│   ├── pop/
│   ├── rock/
│   ├── electronic/
│   ├── hiphop/
│   ├── jazz/
│   └── README.md                   # Instrucoes para popular a biblioteca
├── voice_samples/                  # Amostras de voz do usuario
├── output/                         # Outputs gerados (gitignored)
└── tests/
    ├── test_lyrics_formatter.py
    ├── test_prompt_builder.py
    ├── test_config.py
    └── test_reference_library.py
```

---

## 3. Especificacoes Funcionais Detalhadas

### 3.1 Modulo: CLI (cli.py)

**Comando principal:** `ace-music generate`

**Fluxo interativo:**

```
$ ace-music generate

  Descritivo do estilo musical: Pop alegre para o verao com batidas tropicais
  
  Caminho para o arquivo de letra (.txt): ./letras/verao.txt
  (ou cole a letra diretamente, termine com linha vazia)
  
  Caminho para amostra de voz (.wav): ./voice_samples/minha_voz.wav
  
  [Opcional] Referencia de masterizacao: (Enter para usar biblioteca padrao)
  [Opcional] Separar stems para boost vocal? [s/N]: N
  [Opcional] Numero de variacoes [3]: 3

  Verificando servidor ACE-Step... OK (localhost:8001)
  Formatando letra... 4 secoes detectadas, tags inseridas
  Construindo prompt... CoT ativado, caption expandido
  
  Gerando variacao 1/3... [=====>          ] 35% (seed: 42)
  Gerando variacao 2/3... [=====>          ] 35% (seed: 137)
  Gerando variacao 3/3... [=====>          ] 35% (seed: 256)
  
  Masterizando 3 faixas com referencia: references/pop/dua_lipa_ref.flac
  Masterizacao concluida.
  
  Output salvo em: output/verao_tropical/2026-03-02_143022/
  - master_1.flac (seed:42)  | master_2.flac (seed:137) | master_3.flac (seed:256)
```

**Argumentos nao-interativos (modo batch):**

```bash
ace-music generate \
  --style "Pop alegre para o verao" \
  --lyrics ./letras/verao.txt \
  --voice ./voice_samples/minha_voz.wav \
  --reference ./my_ref.flac \
  --stems \
  --variations 3 \
  --output-dir ./output/projeto_x
```

**Subcomandos adicionais:**

| Comando | Descricao |
|---|---|
| `ace-music server start` | Inicia o servidor ACE-Step em background |
| `ace-music server stop` | Para o servidor ACE-Step |
| `ace-music server status` | Verifica status e saude do servidor |
| `ace-music references list` | Lista referencias disponiveis por genero |
| `ace-music references add <genero> <arquivo>` | Adiciona referencia a biblioteca |
| `ace-music config show` | Mostra configuracao ativa |
| `ace-music config init` | Cria .env e config.toml a partir dos templates |

### 3.2 Modulo: Lyrics Formatter (lyrics_formatter.py)

**Responsabilidade:** Receber texto bruto de letra e garantir que contenha tags estruturais validas para o ACE-Step.

**Regras de formatacao:**

1. **Deteccao de tags existentes**: Se o texto ja contem tags como `[Verse]`, `[Chorus]`, etc., manter intactas
2. **Insercao automatica**: Se nenhuma tag for detectada, aplicar heuristica:
   - Primeiro bloco de texto -> `[Intro]` (se <= 2 linhas) ou `[Verse 1]`
   - Blocos separados por linha vazia -> alternar `[Verse N]` e `[Chorus]`
   - Ultimo bloco curto (<= 2 linhas) -> `[Outro]`
   - Bloco repetido identico -> `[Chorus]`
3. **Validacao**: Garantir que existe pelo menos um `[Verse]` e um `[Chorus]`
4. **Sanitizacao**: Remover caracteres Unicode problematicos, normalizar quebras de linha
5. **Suporte a idioma**: Reconhecer e preservar acentuacao PT-BR; aceitar EN sem restricoes

**Tags suportadas (passthrough direto):**

```
[Intro] [Verse] [Verse 1] [Verse 2] [Verse 3]
[Pre-Chorus] [Chorus] [Bridge] [Outro]
[Instrumental] [Break] [Hook]
[whispered] [falsetto] [raspy vocal] [powerful belting]
[spoken word] [ad-lib]
```

**Interface:**

```python
class LyricsFormatter:
    def format(self, raw_text: str, language: str = "auto") -> FormattedLyrics:
        """
        Retorna FormattedLyrics com:
        - formatted_text: str  (letra com tags)
        - sections: list[Section]  (secoes detectadas)
        - warnings: list[str]  (problemas encontrados)
        - has_existing_tags: bool
        """
    
    def validate(self, formatted_text: str) -> ValidationResult:
        """Valida se a letra formatada atende requisitos minimos."""
```

### 3.3 Modulo: Prompt Builder (prompt_builder.py)

**Responsabilidade:** Construir o payload JSON completo para a API do ACE-Step.

**Logica de construcao:**

```python
@dataclass
class GenerationRequest:
    style_description: str          # Input do usuario
    formatted_lyrics: str           # Output do LyricsFormatter
    voice_sample_path: Path         # Caminho absoluto .wav
    reference_audio_path: Path | None  # Override de referencia
    num_variations: int = 3
    enable_stems: bool = False

class PromptBuilder:
    def build_payloads(self, request: GenerationRequest) -> list[dict]:
        """
        Gera N payloads (um por variacao) com seeds distintas.
        
        Cada payload segue esta estrutura:
        {
            "task_type": "text2music",
            "caption": "<style_description>",
            "lyrics": "<formatted_lyrics>",
            "reference_audio": "<absolute_path_to_wav>",
            "audio_format": "flac",
            "use_cot_metas": true,
            "use_cot_caption": true,
            "instrumental": false,
            "constrained_decoding_debug": false,
            "seeds": [<seed_n>],
            "lm_batch_chunk_size": 256
        }
        """
```

**Regras de negocio:**

1. `task_type` e SEMPRE `text2music` (nunca `cover`)
2. `audio_format` e SEMPRE `flac` (nunca `mp3`)
3. `use_cot_caption` e SEMPRE `true` (expansao semantica do LLM)
4. `use_cot_metas` e SEMPRE `true` (deducao automatica de BPM, key, time signature)
5. `instrumental` e `false` por padrao (a menos que a letra esteja vazia)
6. Seeds sao geradas aleatoriamente mas armazenadas em metadata para reprodutibilidade
7. `reference_audio` recebe o path absoluto da amostra de voz (nao da referencia de masterizacao)
8. `lm_batch_chunk_size` fixo em 256 (otimo para M4 32GB)

### 3.4 Modulo: ACE Client (ace_client.py)

**Responsabilidade:** Comunicacao HTTP com o servidor ACE-Step local.

**Interface:**

```python
class ACEClient:
    def __init__(self, base_url: str = "http://localhost:8001", api_key: str | None = None):
        self.client = httpx.AsyncClient(base_url=base_url, timeout=600.0)
    
    async def health_check(self) -> ServerStatus:
        """GET /health ou similar. Retorna status do modelo carregado."""
    
    async def generate(self, payload: dict) -> GenerationResult:
        """
        POST /generate (ou endpoint equivalente).
        
        Comportamento:
        1. Envia payload JSON
        2. Entra em polling loop com backoff exponencial (2s, 4s, 8s...)
        3. Retorna caminho do arquivo FLAC gerado
        4. Timeout apos 10 minutos por geracao
        
        Retorna GenerationResult com:
        - audio_path: Path
        - generation_time_seconds: float
        - seed_used: int
        - model_metadata: dict
        """
    
    async def generate_batch(self, payloads: list[dict]) -> list[GenerationResult]:
        """
        Gera multiplas variacoes sequencialmente.
        (Sequencial porque o M4 nao tem VRAM separada para batch parallel)
        """
```

**Tratamento de erros:**

| Erro | Acao |
|---|---|
| Servidor nao responde | Oferecer iniciar automaticamente via `server_manager` |
| OOM (Out of Memory) | Sugerir reduzir para LLM 1.7B ou fechar apps |
| Timeout na geracao | Retry 1x; se persistir, reportar e salvar payload para debug |
| Audio corrompido | Regenerar com seed diferente |
| API key invalida | Orientar configuracao do .env |

### 3.5 Modulo: Server Manager (server_manager.py)

**Responsabilidade:** Gerenciar o ciclo de vida do servidor ACE-Step.

**Operacoes:**

```python
class ServerManager:
    def __init__(self, ace_step_dir: Path, env_config: dict):
        """
        ace_step_dir: caminho para o clone do ACE-Step-1.5
        env_config: variaveis de .env
        """
    
    async def start(self) -> bool:
        """
        1. Verifica se a porta 8001 ja esta em uso
        2. Executa 'uv run acestep-api' em subprocess
        3. Aguarda health check positivo (polling com timeout 120s)
        4. Retorna True se servidor pronto
        
        Variaveis de ambiente injetadas:
        - LM_MODEL_PATH=acestep-5Hz-lm-4B
        - PORT=8001
        - LANGUAGE=en
        - ACESTEP_API_KEY=<do .env>
        """
    
    async def stop(self) -> bool:
        """Para o processo do servidor graciosamente (SIGTERM, depois SIGKILL)."""
    
    async def status(self) -> ServerStatus:
        """Retorna status, PID, uso de memoria, modelo carregado."""
    
    async def ensure_running(self) -> bool:
        """start() se nao estiver rodando; no-op se ja estiver."""
```

**Configuracao via .env:**

```env
# === ACE-Step Server ===
ACESTEP_DIR=/path/to/ACE-Step-1.5
ACESTEP_PORT=8001
ACESTEP_HOST=127.0.0.1
ACESTEP_API_KEY=local-dev-key
LM_MODEL_PATH=acestep-5Hz-lm-4B
LANGUAGE=en

# === Workflow ===
DEFAULT_VARIATIONS=3
DEFAULT_AUDIO_FORMAT=flac
REFERENCE_LIBRARY_DIR=./references
OUTPUT_DIR=./output
VOICE_SAMPLES_DIR=./voice_samples
```

### 3.6 Modulo: Mastering Pipeline (mastering.py)

**Responsabilidade:** Pos-processamento do audio bruto para qualidade comercial.

**Fluxo principal (sem stems):**

```python
class MasteringPipeline:
    def __init__(self, reference_library: ReferenceLibrary):
        self.reference_library = reference_library
    
    def master(
        self,
        target_path: Path,           # FLAC bruto do ACE-Step
        genre: str,                   # Genero para selecao de referencia
        reference_override: Path | None = None,
        enable_stems: bool = False,
        vocal_boost_db: float = 2.0,  # Boost em dB para a voz (se stems ativo)
    ) -> MasteringResult:
        """
        Pipeline:
        1. Seleciona referencia (override > biblioteca por genero)
        2. Se enable_stems:
           a. Separa audio em 4 stems via Demucs (vocals, drums, bass, other)
           b. Aplica boost de vocal_boost_db nos vocals
           c. Recombina stems em arquivo temporario
           d. Usa recombinado como target
        3. Executa matchering.process(target, reference, output)
        4. Valida output (nao silencioso, duracao correta)
        5. Retorna MasteringResult
        """
```

**Integracao Matchering:**

```python
import matchering as mg

def _matchering_process(self, target: Path, reference: Path, output: Path) -> None:
    mg.process(
        target=str(target),
        reference=str(reference),
        results=[
            mg.pcm24(str(output)),  # FLAC 24-bit output
        ]
    )
```

**Integracao Demucs (opcional):**

```python
def _separate_stems(self, audio_path: Path, output_dir: Path) -> StemPaths:
    """
    Executa: demucs --two-stems=vocals <audio_path> -o <output_dir>
    Ou 4 stems: demucs <audio_path> -o <output_dir>
    
    Retorna StemPaths com:
    - vocals: Path
    - drums: Path
    - bass: Path
    - other: Path
    """

def _boost_vocals(self, vocal_path: Path, boost_db: float) -> Path:
    """Aplica ganho em dB ao stem vocal usando pydub/soundfile."""

def _recombine_stems(self, stems: StemPaths) -> Path:
    """Soma todos os stems em um unico arquivo FLAC."""
```

### 3.7 Modulo: Reference Library (reference_library.py)

**Responsabilidade:** Gerenciar a biblioteca de faixas de referencia de masterizacao organizadas por genero.

**Estrutura no disco:**

```
references/
├── pop/
│   ├── dua_lipa_levitating.flac
│   └── the_weeknd_blinding_lights.flac
├── rock/
│   ├── foo_fighters_everlong.flac
│   └── arctic_monkeys_do_i_wanna_know.flac
├── electronic/
│   ├── deadmau5_strobe.flac
│   └── flume_never_be_like_you.flac
├── hiphop/
│   ├── kendrick_lamar_humble.flac
│   └── tyler_creator_earfquake.flac
├── jazz/
│   └── kamasi_washington_fists_of_fury.flac
├── metal/
│   └── gojira_stranded.flac
├── sertanejo/
│   └── referencia_sertanejo.flac
├── mpb/
│   └── referencia_mpb.flac
└── _default/
    └── general_reference.flac      # Fallback universal
```

**Interface:**

```python
class ReferenceLibrary:
    def __init__(self, library_dir: Path):
        self.library_dir = library_dir
    
    def find_reference(self, genre: str) -> Path | None:
        """
        Busca hierarquica:
        1. Genero exato (ex: 'pop' -> references/pop/)
        2. Genero fuzzy (ex: 'tropical pop' -> references/pop/)
        3. Fallback para _default/
        4. None se biblioteca vazia
        
        Se multiplas referencias no genero, seleciona aleatoriamente.
        """
    
    def list_genres(self) -> list[GenreInfo]:
        """Lista todos os generos com contagem de referencias."""
    
    def add_reference(self, genre: str, audio_path: Path) -> Path:
        """Copia/move arquivo para a pasta do genero. Cria pasta se nao existir."""
    
    def validate_library(self) -> LibraryStatus:
        """Verifica integridade: arquivos validos, formatos suportados, etc."""
```

**Mapeamento fuzzy de generos:**

```python
GENRE_ALIASES = {
    "pop": ["pop", "synthpop", "indie pop", "dance pop", "tropical pop", "k-pop"],
    "rock": ["rock", "indie rock", "alternative", "punk", "grunge", "post-rock"],
    "electronic": ["electronic", "edm", "house", "techno", "trance", "dubstep", "synthwave", "lo-fi"],
    "hiphop": ["hip-hop", "hip hop", "hiphop", "rap", "trap", "boom bap"],
    "jazz": ["jazz", "smooth jazz", "bebop", "fusion", "bossa nova"],
    "metal": ["metal", "heavy metal", "death metal", "black metal", "metalcore", "progressive metal"],
    "sertanejo": ["sertanejo", "sertanejo universitario", "country brasileiro"],
    "mpb": ["mpb", "musica popular brasileira", "bossa", "samba", "forro"],
    "classical": ["classical", "orchestral", "chamber", "symphony"],
    "rnb": ["r&b", "rnb", "soul", "neo-soul", "funk"],
}
```

### 3.8 Modulo: Output Manager (output_manager.py)

**Responsabilidade:** Organizar outputs, gerar metadados, manter historico.

**Estrutura de output por geracao:**

```
output/
└── <nome_projeto>/
    └── <YYYY-MM-DD_HHMMSS>/
        ├── raw/
        │   ├── variacao_1_seed42.flac
        │   ├── variacao_2_seed137.flac
        │   └── variacao_3_seed256.flac
        ├── master/
        │   ├── master_1_seed42.flac
        │   ├── master_2_seed137.flac
        │   └── master_3_seed256.flac
        ├── stems/                          # Apenas se --stems ativo
        │   ├── variacao_1/
        │   │   ├── vocals.flac
        │   │   ├── drums.flac
        │   │   ├── bass.flac
        │   │   └── other.flac
        │   └── ...
        └── metadata.json
```

**Formato de metadata.json:**

```json
{
    "version": "1.0",
    "created_at": "2026-03-02T14:30:22-03:00",
    "project_name": "verao_tropical",
    "inputs": {
        "style_description": "Pop alegre para o verao com batidas tropicais",
        "lyrics_file": "./letras/verao.txt",
        "voice_sample": "./voice_samples/minha_voz.wav",
        "language": "pt"
    },
    "generation": {
        "model": "ACE-Step 1.5",
        "lm_model": "acestep-5Hz-lm-4B",
        "task_type": "text2music",
        "audio_format": "flac",
        "use_cot_caption": true,
        "use_cot_metas": true,
        "variations": [
            {"seed": 42, "generation_time_s": 45.2, "file": "raw/variacao_1_seed42.flac"},
            {"seed": 137, "generation_time_s": 43.8, "file": "raw/variacao_2_seed137.flac"},
            {"seed": 256, "generation_time_s": 44.1, "file": "raw/variacao_3_seed256.flac"}
        ]
    },
    "mastering": {
        "engine": "matchering-2.0",
        "reference_used": "references/pop/dua_lipa_levitating.flac",
        "stems_enabled": false,
        "vocal_boost_db": null,
        "outputs": [
            "master/master_1_seed42.flac",
            "master/master_2_seed137.flac",
            "master/master_3_seed256.flac"
        ]
    },
    "formatted_lyrics": "[Verse 1]\nSol na pele...\n\n[Chorus]\nVem dancar...",
    "expanded_caption": null,
    "system": {
        "platform": "darwin",
        "chip": "Apple M4",
        "memory_gb": 32,
        "python_version": "3.12.x",
        "accelerator": "mps"
    }
}
```

### 3.9 Modulo: Config (config.py)

**Responsabilidade:** Carregar, validar e fornecer acesso tipado a configuracao.

```python
@dataclass
class WorkflowConfig:
    # Servidor ACE-Step
    acestep_dir: Path
    acestep_port: int = 8001
    acestep_host: str = "127.0.0.1"
    acestep_api_key: str = "local-dev-key"
    lm_model_path: str = "acestep-5Hz-lm-4B"
    language: str = "en"
    
    # Workflow
    default_variations: int = 3
    default_audio_format: str = "flac"
    reference_library_dir: Path = Path("./references")
    output_dir: Path = Path("./output")
    voice_samples_dir: Path = Path("./voice_samples")
    
    # Mastering
    default_vocal_boost_db: float = 2.0
    mastering_format: str = "pcm24"  # 24-bit FLAC
    
    # Performance
    lm_batch_chunk_size: int = 256
    generation_timeout_s: int = 600
    server_startup_timeout_s: int = 120
    polling_interval_s: float = 2.0

    @classmethod
    def load(cls) -> "WorkflowConfig":
        """Carrega de .env + config.toml com fallbacks para defaults."""
    
    def validate(self) -> list[str]:
        """Retorna lista de erros de validacao (vazia se tudo ok)."""
```

**config.toml:**

```toml
[server]
acestep_dir = "/Users/<user>/ACE-Step-1.5"
port = 8001
host = "127.0.0.1"
api_key = "local-dev-key"
lm_model = "acestep-5Hz-lm-4B"

[workflow]
default_variations = 3
audio_format = "flac"

[mastering]
vocal_boost_db = 2.0
format = "pcm24"

[paths]
references = "./references"
output = "./output"
voice_samples = "./voice_samples"

[performance]
lm_batch_chunk_size = 256
generation_timeout = 600
server_startup_timeout = 120
polling_interval = 2.0
```

---

## 4. Fluxo de Execucao Detalhado

### 4.1 Primeira Execucao (Setup)

```
1. Usuario instala o projeto:
   $ git clone <repo> && cd workflow-ace-step
   $ uv sync

2. Usuario configura o ambiente:
   $ ace-music config init
   -> Cria .env e config.toml a partir dos templates
   -> Solicita caminho do ACE-Step-1.5
   -> Valida que Python 3.12 esta ativo
   -> Valida que FFmpeg esta instalado (necessario para Demucs)

3. Usuario popula a biblioteca de referencias:
   $ ace-music references add pop ./minhas_refs/dua_lipa.flac
   $ ace-music references add rock ./minhas_refs/foo_fighters.flac
   (O sistema nunca distribui arquivos de audio com copyright)

4. Usuario inicia o servidor:
   $ ace-music server start
   -> Aguarda ~60-90s para carregar modelos na memoria MPS
```

### 4.2 Fluxo de Geracao (uso normal)

```
Passo 1: ENTRADA
  - Usuario executa `ace-music generate`
  - CLI coleta: estilo, letra (arquivo ou inline), amostra de voz
  - Parametros opcionais: referencia override, stems, num variacoes

Passo 2: VALIDACAO
  - config.py valida .env e config.toml
  - Verifica arquivo de voz existe e e .wav/.flac
  - Verifica servidor ACE-Step responde (health check)
  - Se servidor offline: oferecer iniciar automaticamente

Passo 3: PRE-PROCESSAMENTO
  - lyrics_formatter.py analisa a letra bruta
  - Detecta idioma (PT ou EN)
  - Insere tags estruturais se ausentes
  - Valida resultado (pelo menos [Verse] + [Chorus])
  - Exibe warnings ao usuario se houver problemas

Passo 4: CONSTRUCAO DE PAYLOADS
  - prompt_builder.py cria N payloads (1 por variacao)
  - Seeds aleatorias e unicas por variacao
  - Todos os flags de qualidade ativados (CoT, FLAC, etc.)

Passo 5: GERACAO
  - ace_client.py envia payloads sequencialmente ao servidor
  - Progress bar por variacao
  - Cada geracao: ~20-60s no M4 (dependendo da duracao da musica)
  - Arquivos FLAC brutos salvos em output/<projeto>/raw/

Passo 6: SELECAO DE REFERENCIA
  - reference_library.py identifica genero a partir do style_description
  - Busca referencia na biblioteca (ou usa override do usuario)
  - Se nenhuma referencia encontrada: avisa e pula masterizacao

Passo 7: POS-PROCESSAMENTO (MASTERING)
  - mastering.py recebe cada FLAC bruto
  - Se --stems: separa com Demucs, aplica boost vocal, recombina
  - Matchering 2.0 processa TARGET (bruto/recombinado) + REFERENCE
  - Output: FLAC 24-bit masterizado

Passo 8: OUTPUT
  - output_manager.py organiza arquivos na estrutura padrao
  - Gera metadata.json com todos os parametros para reprodutibilidade
  - Exibe resumo com caminhos dos arquivos finais
```

### 4.3 Diagrama de Sequencia

```
Usuario     CLI        LyricsFmt   PromptBld   ACEClient   Server    Mastering   RefLib     OutputMgr
  |          |            |           |           |          |           |          |           |
  |--input-->|            |           |           |          |           |          |           |
  |          |--format--->|           |           |          |           |          |           |
  |          |<--lyrics---|           |           |          |           |          |           |
  |          |--build---->|---------->|           |          |           |          |           |
  |          |            |<-payloads-|           |          |           |          |           |
  |          |--health----|-----------|--check--->|--ping--->|           |          |           |
  |          |<--ok-------|-----------|-----------|----------|           |          |           |
  |          |            |           |           |          |           |          |           |
  |          |  (loop 3x variacoes)  |           |          |           |          |           |
  |          |--generate--|-----------|--POST---->|--infer-->|           |          |           |
  |<-progress|            |           |<-poll---->|          |           |          |           |
  |          |            |           |<--FLAC----|----------|           |          |           |
  |          |  (end loop)            |           |          |           |          |           |
  |          |            |           |           |          |           |          |           |
  |          |--find-ref--|-----------|-----------|----------|-----------|--search->|           |
  |          |<--ref------|-----------|-----------|----------|-----------|----------|           |
  |          |            |           |           |          |           |          |           |
  |          |  (loop 3x masterizacao)            |          |           |          |           |
  |          |--master----|-----------|-----------|----------|--process->|          |           |
  |          |<--master---|-----------|-----------|----------|-----------|          |           |
  |          |  (end loop)            |           |          |           |          |           |
  |          |            |           |           |          |           |          |           |
  |          |--save------|-----------|-----------|----------|-----------|--------->|           |
  |          |<--paths----|-----------|-----------|----------|-----------|----------|           |
  |<-summary-|            |           |           |          |           |          |           |
```

---

## 5. Requisitos Nao-Funcionais

### 5.1 Performance

| Metrica | Target | Justificativa |
|---|---|---|
| Tempo de geracao por variacao | < 60s | M4 MPS com modelo 4B |
| Tempo total (3 variacoes + master) | < 5 min | Fluxo completo end-to-end |
| Uso de memoria pico | < 24GB | Margem de 8GB para macOS e apps |
| Startup do servidor | < 120s | Carregamento dos modelos em MPS |
| Masterizacao por faixa | < 30s | Matchering e computacionalmente leve |

### 5.2 Confiabilidade

- **Retry automatico**: 1 retry com seed diferente em caso de falha de geracao
- **Graceful degradation**: Se Demucs falha, prossegue sem separacao de stems
- **Preservacao de estado**: metadata.json salvo mesmo em falha parcial (com status de erro)
- **Idempotencia**: Mesma seed + mesmos inputs = mesmo output (reprodutibilidade)
- **Cleanup**: Arquivos temporarios removidos apos conclusao ou falha

### 5.3 Usabilidade

- **Mensagens claras**: Erros em portugues e ingles, com sugestoes de resolucao
- **Progress feedback**: Barra de progresso para cada etapa longa
- **Help integrado**: `--help` detalhado em todos os subcomandos
- **Auto-complete**: Shell completion via Typer para bash/zsh
- **Modo verbose**: Flag `--verbose` para debug detalhado

### 5.4 Seguranca

- **API key local**: Previne acesso nao autorizado ao servidor se exposto na rede
- **Paths validados**: Prevencao de path traversal em todos os inputs de arquivo
- **Sem telemetria**: Nenhum dado enviado para servidores externos
- **Gitignore**: .env, output/, voice_samples/ excluidos do repositorio

---

## 6. Validacao da Amostra de Voz

**Requisitos da amostra para transferencia zero-shot otima:**

| Aspecto | Requisito | Validacao |
|---|---|---|
| Formato | .wav ou .flac | Verificar extensao e header |
| Sample rate | >= 16kHz (ideal 44.1kHz) | Ler metadata com soundfile |
| Canais | Mono preferido | Converter stereo para mono se necessario |
| Duracao | 5-30 segundos | Alertar se fora do range |
| Conteudo | Vocal isolada, sem instrumentos | Aviso (nao bloqueante) |
| Qualidade | Sem clipping, sem eco excessivo | Analise basica de pico |
| Silencio | < 30% de silencio no arquivo | Deteccao de silencio |

**Acoes automaticas:**

```python
class VoiceValidator:
    def validate(self, audio_path: Path) -> VoiceValidationResult:
        """
        Retorna:
        - is_valid: bool
        - warnings: list[str]  (problemas nao-bloqueantes)
        - errors: list[str]    (problemas que impedem uso)
        - suggested_actions: list[str]
        """
    
    def preprocess(self, audio_path: Path) -> Path:
        """
        Aplica correcoes automaticas:
        1. Converte para WAV se necessario
        2. Converte stereo -> mono
        3. Resample para 44.1kHz se < 16kHz
        4. Trim de silencio no inicio/fim
        Retorna caminho do arquivo processado.
        """
```

---

## 7. Tratamento de Erros e Edge Cases

### 7.1 Tabela de Erros

| Codigo | Cenario | Acao | Mensagem ao Usuario |
|---|---|---|---|
| E001 | Servidor ACE-Step offline | Oferecer start automatico | "Servidor nao encontrado. Iniciar agora? [S/n]" |
| E002 | Porta 8001 em uso por outro processo | Sugerir porta alternativa | "Porta 8001 ocupada. Configure outra em config.toml" |
| E003 | Arquivo de voz nao encontrado | Abortar com path sugerido | "Arquivo nao encontrado: <path>" |
| E004 | Formato de voz invalido | Listar formatos aceitos | "Formato nao suportado. Use .wav ou .flac" |
| E005 | Letra sem tags e muito curta (<4 linhas) | Warning + prosseguir | "Letra muito curta. A qualidade pode ser afetada." |
| E006 | Nenhuma referencia de masterizacao | Pular masterizacao | "Sem referencia para masterizacao. Salvando audio bruto." |
| E007 | OOM durante geracao | Sugerir modelo menor | "Memoria insuficiente. Tente LM 1.7B em config.toml" |
| E008 | Demucs nao instalado (--stems) | Instalar ou pular | "Demucs nao encontrado. Instalar? [S/n]" |
| E009 | FFmpeg ausente | Bloqueante para stems | "FFmpeg necessario. Instale: brew install ffmpeg" |
| E010 | Timeout na geracao | Retry 1x | "Geracao excedeu 10min. Tentando novamente..." |
| E011 | ACE-Step dir nao configurado | Guiar config | "Configure ACESTEP_DIR no .env ou config.toml" |
| E012 | Python != 3.12 | Bloqueante | "Python 3.12 necessario. Versao atual: <version>" |

### 7.2 Edge Cases

1. **Letra vazia**: Setar `instrumental: true` automaticamente, avisar usuario
2. **Letra com emojis**: Remover emojis silenciosamente (Unicode sanitization)
3. **Amostra de voz com musica de fundo**: Warning nao-bloqueante
4. **Disco cheio durante geracao**: Verificar espaco antes de iniciar (min 5GB)
5. **Servidor morre durante geracao**: Detectar, reportar parcial, salvar metadata
6. **Usuario cancela (Ctrl+C)**: Graceful shutdown, limpar temporarios, salvar metadata parcial
7. **Referencia de masterizacao em MP3**: Aceitar mas avisar sobre qualidade

---

## 8. Dependencias e Instalacao

### 8.1 pyproject.toml

```toml
[project]
name = "workflow-ace-step"
version = "0.1.0"
description = "Automacao local de geracao musical com ACE-Step 1.5"
requires-python = ">=3.12,<3.13"

[project.scripts]
ace-music = "workflow_ace_step.cli:app"

[project.dependencies]
typer = ">=0.12"
httpx = ">=0.27"
python-dotenv = ">=1.0"
tomli = ">=2.0"
soundfile = ">=0.12"
pydub = ">=0.25"
matchering = ">=2.0"
rich = ">=13.0"           # Progress bars, tabelas, formatacao
pydantic = ">=2.0"        # Validacao de modelos de dados

[project.optional-dependencies]
stems = [
    "demucs>=4.0",
]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "ruff>=0.5",
]
```

### 8.2 Pre-requisitos do Sistema

```bash
# 1. Python 3.12 (via Homebrew ou pyenv)
brew install python@3.12
# ou
pyenv install 3.12.8

# 2. uv (gerenciador de pacotes)
curl -LsSf https://astral.sh/uv/install.sh | sh

# 3. FFmpeg (necessario para Demucs e manipulacao de audio)
brew install ffmpeg

# 4. ACE-Step 1.5 (clone separado)
git clone https://github.com/ACE-Step/ACE-Step-1.5.git ~/ACE-Step-1.5
cd ~/ACE-Step-1.5 && uv sync

# 5. Este projeto
git clone <repo> && cd workflow-ace-step
uv sync
# Para suporte a stems:
uv sync --extra stems
```

---

## 9. Testes

### 9.1 Estrategia de Testes

| Tipo | Escopo | Ferramenta |
|---|---|---|
| Unitarios | lyrics_formatter, prompt_builder, reference_library, config, voice_validator | pytest |
| Integracao | ace_client (mock do servidor), mastering pipeline (com fixtures de audio) | pytest + fixtures |
| End-to-end | Fluxo completo com servidor ACE-Step real | pytest (marcado como slow) |
| Smoke test | Verificacao rapida de que CLI sobe e help funciona | subprocess |

### 9.2 Fixtures de Teste

```
tests/
├── fixtures/
│   ├── sample_voice.wav          # 10s de vocal limpa (gerada sinteticamente)
│   ├── sample_reference.flac     # Sine wave para test do matchering
│   ├── lyrics_with_tags.txt      # Letra ja formatada
│   ├── lyrics_without_tags.txt   # Letra bruta sem tags
│   ├── lyrics_minimal.txt        # Letra com 2 linhas
│   └── lyrics_empty.txt          # Arquivo vazio
```

### 9.3 Casos de Teste Criticos

```
test_lyrics_formatter.py:
  - test_detects_existing_tags
  - test_inserts_verse_chorus_tags
  - test_handles_empty_input
  - test_handles_single_paragraph
  - test_identifies_repeated_chorus
  - test_preserves_inline_vocal_tags
  - test_sanitizes_unicode
  - test_detects_language_pt
  - test_detects_language_en

test_prompt_builder.py:
  - test_builds_valid_payload
  - test_always_sets_flac_format
  - test_always_enables_cot
  - test_generates_unique_seeds
  - test_sets_text2music_task_type
  - test_includes_reference_audio_path
  - test_instrumental_when_no_lyrics

test_reference_library.py:
  - test_finds_exact_genre
  - test_finds_fuzzy_genre
  - test_falls_back_to_default
  - test_returns_none_when_empty
  - test_adds_new_reference
  - test_creates_genre_dir

test_config.py:
  - test_loads_from_env
  - test_loads_from_toml
  - test_validates_acestep_dir_exists
  - test_validates_python_version
  - test_defaults_are_sensible
```

---

## 10. Fases de Implementacao

### Fase 1: Fundacao (MVP)
**Escopo:** CLI basica + formatador de letras + construtor de payload + cliente ACE-Step
**Resultado:** Gerar 1 musica via CLI com letra formatada, sem masterizacao
**Estimativa:** 2-3 dias

### Fase 2: Masterizacao
**Escopo:** Matchering + biblioteca de referencias + output manager
**Resultado:** Geracao + masterizacao automatica com referencia por genero
**Estimativa:** 1-2 dias

### Fase 3: Polimento
**Escopo:** 3 variacoes, server manager, progress bars, error handling robusto
**Resultado:** Fluxo completo e polido para uso diario
**Estimativa:** 1-2 dias

### Fase 4: Stems (Opcional)
**Escopo:** Demucs, separacao de stems, vocal boost, recombinacao
**Resultado:** Pipeline completo com controle granular de voz
**Estimativa:** 1 dia

### Fase 5: Testes e Documentacao
**Escopo:** Suite de testes completa, README, exemplos
**Resultado:** Projeto pronto para uso e manutencao
**Estimativa:** 1 dia

---

## 11. Riscos e Mitigacoes

| Risco | Probabilidade | Impacto | Mitigacao |
|---|---|---|---|
| API do ACE-Step muda entre versoes | Media | Alto | Pinnar versao, testes de integracao |
| MPS nao suporta operacao do modelo | Baixa | Alto | Fallback para CPU (lento mas funcional) |
| Matchering produz artefatos | Media | Medio | Permitir pular masterizacao, exportar bruto |
| Demucs consome muita memoria | Media | Baixo | Processar stems sequencialmente |
| Qualidade vocal zero-shot insuficiente | Media | Alto | Documentar requisitos de amostra, sugerir LoRA |
| Espaco em disco insuficiente | Baixa | Medio | Validacao pre-geracao, cleanup automatico |

---

## 12. Glossario

| Termo | Definicao |
|---|---|
| **ACE-Step** | Modelo fundacional open-source de geracao musical (Diffusion Transformer + LLM) |
| **DiT** | Diffusion Transformer - componente que sintetiza o audio |
| **LLM** | Large Language Model - componente que planeja a estrutura musical |
| **MPS** | Metal Performance Shaders - backend de aceleracao Apple Silicon |
| **CoT** | Chain-of-Thought - tecnica onde o LLM raciocina passo a passo |
| **DCAE** | Deep Compression AutoEncoder - comprime representacoes latentes de audio |
| **Zero-Shot** | Transferencia de timbre sem necessidade de treinamento adicional |
| **LoRA** | Low-Rank Adaptation - fine-tuning leve para personalizar o modelo |
| **Matchering** | Biblioteca open-source de masterizacao por referencia |
| **Demucs** | Rede neural para separacao de stems de audio (vocals, drums, bass, other) |
| **Stems** | Canais individuais separados de uma mixagem (voz, bateria, baixo, outros) |
| **FLAC** | Free Lossless Audio Codec - formato de audio sem perda de qualidade |
| **Ducking** | Tecnica de reduzir instrumentos para destacar a voz |
| **RMS** | Root Mean Square - medida de volume medio percebido |
| **Target** | Audio bruto que sera masterizado (no contexto do Matchering) |
| **Reference** | Audio comercial usado como modelo de masterizacao |
