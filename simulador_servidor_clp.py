"""
simulador_servidor_clp.py - Servidor CLP Siemens Simulado
==========================================================
Emula um CLP Siemens S7-1200/1500 abrindo a porta TCP 102 localmente
e injetando dados industriais realistas em um Data Block (DB10).

O Dashboard Streamlit (app.py) pode conectar a este servidor via
protocolo S7Comm usando a classe SiemensPLC com IP="127.0.0.1".

Arquitetura:
  [simulador_servidor_clp.py]  →  TCP:102/S7Comm  →  [app.py / plc_comm.py]
  Servidor snap7.Server()                              Cliente snap7.Client()

Mapa de Memória - DB10 (14 bytes):
  Offset  0  → Velocidade_Motor   (REAL, 4 bytes) : RPM
  Offset  4  → Temperatura_Mancal (REAL, 4 bytes) : °C
  Offset  8  → Corrente_Fase      (REAL, 4 bytes) : A
  Offset 12  → Disjuntor_OK       (BOOL, bit 0)   : Estado do disjuntor
  Offset 12  → Emergencia_Ativa   (BOOL, bit 1)   : E-Stop

Execução:
  python simulador_servidor_clp.py

  Em outro terminal, rode o dashboard:
  streamlit run app.py
  (Configure IP=127.0.0.1 na sidebar e clique em Conectar)
"""

import ctypes
import json
import math
import random
import time
import sys
from pathlib import Path

import snap7
import snap7.util

# ---------------------------------------------------------------------------
try:
    _SRV_AREA_DB = snap7.SrvArea.DB      # API v2.x (versão instalada)
except AttributeError:
    try:
        import snap7.types
        # Se for v1.x, srvAreaDB pode ser um inteiro ou enum. 
        # Embrulhamos em uma classe mock para ter suporte ao atributo .name exigido pelo logger.
        class FakeEnum:
            def __init__(self, value, name):
                self.value = value
                self.name = name
            def __int__(self):
                return self.value
        _SRV_AREA_DB = FakeEnum(snap7.types.srvAreaDB, "srvAreaDB")
    except (ImportError, AttributeError):
        class DefaultFakeEnum:
            def __init__(self, value, name):
                self.value = value
                self.name = name
            def __int__(self):
                return self.value
        _SRV_AREA_DB = DefaultFakeEnum(0, "DB")

# ---------------------------------------------------------------------------
# Constantes de simulação do processo
# ---------------------------------------------------------------------------
DB_NUMBER: int = 10          # Número do Data Block registrado no servidor
DB_SIZE: int = 14            # Tamanho total do buffer em bytes

# Parâmetros nominais do motor simulado
VEL_NOMINAL: float = 1500.0
VEL_RUIDO: float = 15.0
TEMP_INICIAL: float = 65.0
TEMP_LIMITE_PICO: float = 85.0
COR_NOMINAL: float = 120.0
COR_RUIDO: float = 5.0
COR_PICO: float = 200.0
PROB_FALHA: float = 0.05
TEMPO_PARADA: int = 5
INTERVALO_CICLO: float = 1.0

# Caminho do arquivo de configuração compartilhada com o painel de controle
CONFIG_FILE: Path = Path(__file__).parent / "sim_config.json"


# ---------------------------------------------------------------------------
# Leitura dinâmica de configuração (suporta alteração em tempo real)
# ---------------------------------------------------------------------------

def _ler_config() -> dict:
    """
    Lê o sim_config.json a cada ciclo. Se o arquivo não existir ou estiver
    corrompido, retorna os valores padrão definidos nas constantes globais.
    """
    defaults = {
        "vel_nominal": VEL_NOMINAL,
        "vel_ruido": VEL_RUIDO,
        "temp_inicial": TEMP_INICIAL,
        "temp_limite_pico": TEMP_LIMITE_PICO,
        "cor_nominal": COR_NOMINAL,
        "cor_ruido": COR_RUIDO,
        "cor_pico": COR_PICO,
        "prob_falha": PROB_FALHA,
        "tempo_parada": TEMPO_PARADA,
        "forcar_trip_disjuntor": False,
        "forcar_emergencia": False,
        "forcar_superaquecimento": False,
    }
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for k, v in defaults.items():
                cfg.setdefault(k, v)
            return cfg
    except Exception:
        pass
    return defaults


def _limpar_flags_forcados() -> None:
    """
    Após executar um evento forçado, reseta os flags no JSON
    para que o evento não se repita no próximo ciclo.
    """
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            cfg["forcar_trip_disjuntor"] = False
            cfg["forcar_emergencia"] = False
            cfg["forcar_superaquecimento"] = False
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Funções utilitárias de display no terminal
# ---------------------------------------------------------------------------

def _linha_separadora(char: str = "─", largura: int = 70) -> str:
    return char * largura


def _print_cabecalho() -> None:
    print(_linha_separadora("═"))
    print("  ⚙️  SERVIDOR CLP SIEMENS SIMULADO  |  snap7.Server  |  TCP:1102")
    print("  DB10 → 14 bytes | S7Comm Protocol | Modo: Portfólio / Desenvolvimento")
    print(_linha_separadora("═"))
    print(f"  {'Variável':<22} {'Offset':<10} {'Tipo':<10} {'Valor Inicial'}")
    print(_linha_separadora())
    print(f"  {'Velocidade_Motor':<22} {'0':<10} {'REAL':<10} {VEL_NOMINAL} RPM")
    print(f"  {'Temperatura_Mancal':<22} {'4':<10} {'REAL':<10} {TEMP_INICIAL} °C")
    print(f"  {'Corrente_Fase':<22} {'8':<10} {'REAL':<10} {COR_NOMINAL} A")
    print(f"  {'Disjuntor_OK':<22} {'12 / bit0':<10} {'BOOL':<10} True")
    print(f"  {'Emergencia_Ativa':<22} {'12 / bit1':<10} {'BOOL':<10} False")
    print(_linha_separadora("═"))
    print("  Aguardando conexão do cliente S7Comm (Dashboard Streamlit)...")


def _print_ciclo(
    ciclo: int,
    velocidade: float,
    temperatura: float,
    corrente: float,
    disjuntor: bool,
    emergencia: bool,
    evento: str = "",
) -> None:
    """Exibe no terminal o estado atual do DB10 a cada ciclo e salva em arquivo de log."""
    ts = time.strftime("%H:%M:%S")
    disj_str = "✅ FECHADO" if disjuntor else "❌ ABERTO"
    emg_str  = "🆘 ATIVO  " if emergencia else "🟢 NORMAL "

    log_line = (f"[{ts}] Ciclo #{ciclo:04d}  │  "
                f"Vel: {velocidade:>8.1f} RPM  │  "
                f"Temp: {temperatura:>6.1f}°C  │  "
                f"Cor: {corrente:>7.1f}A  │  "
                f"Disj: {disj_str}  │  Emg: {emg_str}"
                + (f"  ⚡ {evento}" if evento else ""))
    
    print("  " + log_line)
    
    # Salva em arquivo para diagnóstico
    try:
        with open("sim_terminal.log", "a", encoding="utf-8") as f:
            f.write(log_line + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Funções de escrita no buffer de memória
# ---------------------------------------------------------------------------

def escrever_dados(
    memoria: bytearray,
    velocidade: float,
    temperatura: float,
    corrente: float,
    disjuntor_ok: bool,
    emergencia_ativa: bool,
) -> None:
    """
    Serializa os valores do processo diretamente no buffer compartilhado.

    Args:
        memoria: bytearray de 14 bytes registrado no servidor snap7.
        velocidade: RPM do motor principal.
        temperatura: Temperatura do mancal em °C.
        corrente: Corrente de fase em Ampères.
        disjuntor_ok: True = disjuntor fechado (OK).
        emergencia_ativa: True = E-Stop pressionado.
    """
    # Injeta os REALs (4 bytes cada, big-endian IEEE 754)
    snap7.util.set_real(memoria, 0, velocidade)   # Offset  0 → Velocidade
    snap7.util.set_real(memoria, 4, temperatura)  # Offset  4 → Temperatura
    snap7.util.set_real(memoria, 8, corrente)     # Offset  8 → Corrente

    # Injeta os BOOLs no byte 12
    snap7.util.set_bool(memoria, 12, 0, disjuntor_ok)      # bit 0 → Disjuntor_OK
    snap7.util.set_bool(memoria, 12, 1, emergencia_ativa)  # bit 1 → Emergencia_Ativa


# ---------------------------------------------------------------------------
# Ponto de entrada principal
# ---------------------------------------------------------------------------

def main() -> None:
    """Inicializa o servidor snap7 e executa o laço de simulação industrial."""

    # Limpa arquivo de diagnóstico antigo
    try:
        if Path("sim_terminal.log").exists():
            Path("sim_terminal.log").unlink()
    except Exception:
        pass

    # --- Instancia e configura o servidor snap7 ---
    # Na API v2.x, Server está direto no namespace raiz: snap7.Server()
    server = snap7.Server()

    # Aloca o buffer de memória compartilhada (14 bytes, zerado)
    # No python-snap7 moderno, usamos bytearray diretamente. O servidor retém a referência
    # desse objeto na propriedade interna self.memory_areas, permitindo edições in-place.
    memoria_db = bytearray(DB_SIZE)
    server.memoria_db = memoria_db

    # Registra o buffer como DB10 no servidor S7
    # srvAreaDB = área de Data Blocks (constante 0x84 do protocolo S7Comm)
    server.register_area(_SRV_AREA_DB, DB_NUMBER, memoria_db)

    # Inicia o servidor na porta TCP 1102 (S7Comm customizado para desenvolvimento)
    server.start(tcp_port=1102)

    _print_cabecalho()

    # --- Variáveis de estado do processo simulado ---
    ciclo: int = 0
    t_inicio: float = time.time()

    try:
        while True:
            ciclo += 1
            t: float = time.time() - t_inicio

            # Lê parâmetros do sim_config.json a cada ciclo (hot-reload)
            cfg = _ler_config()
            vel_nominal    = float(cfg["vel_nominal"])
            vel_ruido      = float(cfg["vel_ruido"])
            temp_inicial   = float(cfg["temp_inicial"])
            temp_limite_pk = float(cfg["temp_limite_pico"])
            cor_nominal    = float(cfg["cor_nominal"])
            cor_ruido      = float(cfg["cor_ruido"])
            cor_pico       = float(cfg["cor_pico"])
            prob_falha     = float(cfg["prob_falha"])
            tempo_parada   = int(cfg["tempo_parada"])
            f_trip         = bool(cfg["forcar_trip_disjuntor"])
            f_emg          = bool(cfg["forcar_emergencia"])
            f_super        = bool(cfg["forcar_superaquecimento"])

            # ── Velocidade (RPM) ──────────────────────────────────────────────
            velocidade: float = round(
                vel_nominal
                + vel_ruido * math.sin(2 * math.pi * t / 20.0)
                + random.gauss(0, 3.0),
                1,
            )

            # ── Temperatura (°C) ──────────────────────────────────────────────
            if f_super:
                # Superaquecimento forçado pelo painel de controle
                temperatura = round(temp_limite_pk + 5.0 + random.gauss(0, 0.5), 1)
                evento_temp = f"[FORÇADO] SUPERAQUECIMENTO! Temp={temperatura}°C"
                _limpar_flags_forcados()
            else:
                temp_tendencia: float = temp_inicial + (t / 60.0) * 2.5
                temp_tendencia = min(temp_tendencia, temp_inicial + 27.0)
                temperatura = round(
                    temp_tendencia
                    + 3.0 * math.sin(2 * math.pi * t / 90.0)
                    + random.gauss(0, 0.4),
                    1,
                )
                evento_temp = ""

            # ── Corrente (A) ──────────────────────────────────────────────────
            if temperatura > temp_limite_pk:
                corrente: float = round(cor_pico + random.gauss(0, 4.0), 1)
                if not evento_temp:
                    evento_temp = f"SUPERAQUECIMENTO! Temp={temperatura}°C → Pico!"
            else:
                corrente = round(
                    cor_nominal
                    + cor_ruido * math.sin(2 * math.pi * t / 15.0)
                    + random.gauss(0, 2.0),
                    1,
                )

            # ── Booleanos e eventos ───────────────────────────────────────────
            disjuntor_ok: bool = True
            emergencia_ativa: bool = False
            tipo_falha: str = ""
            evento_falha: str = ""

            # Eventos forçados pelo painel têm prioridade sobre os aleatórios
            if f_trip:
                tipo_falha = "disjuntor"
                evento_falha = f"[FORÇADO] TRIP DO DISJUNTOR por {tempo_parada}s!"
                _limpar_flags_forcados()
            elif f_emg:
                tipo_falha = "emergencia"
                evento_falha = f"[FORÇADO] E-STOP ATIVADO por {tempo_parada}s!"
                _limpar_flags_forcados()
            elif random.random() < prob_falha:
                tipo_falha = random.choice(["disjuntor", "emergencia"])
                evento_falha = (
                    f"TRIP DO DISJUNTOR — Máquina parada por {tempo_parada}s!"
                    if tipo_falha == "disjuntor"
                    else f"E-STOP ATIVADO — Emergência por {tempo_parada}s!"
                )

            if tipo_falha:
                velocidade_parada: float = 0.0
                corrente_parada: float = 0.0
                disjuntor_ok = (tipo_falha != "disjuntor")
                emergencia_ativa = (tipo_falha == "emergencia")

                escrever_dados(memoria_db, velocidade_parada, temperatura,
                               corrente_parada, disjuntor_ok, emergencia_ativa)
                print()
                print(f"  {'!' * 68}")
                _print_ciclo(ciclo, velocidade_parada, temperatura,
                             corrente_parada, disjuntor_ok, emergencia_ativa,
                             evento=evento_falha)
                print(f"  {'!' * 68}")
                print()
                time.sleep(tempo_parada)
                disjuntor_ok = True
                emergencia_ativa = False
                print(f"  [{time.strftime('%H:%M:%S')}] ✅ Sistema restaurado. "
                      f"Retomando operação normal...\n")
                continue

            # ── Injeta valores normais no DB10 ────────────────────────────────
            escrever_dados(memoria_db, velocidade, temperatura, corrente,
                           disjuntor_ok, emergencia_ativa)
            _print_ciclo(ciclo, velocidade, temperatura, corrente,
                         disjuntor_ok, emergencia_ativa, evento=evento_temp)
            time.sleep(INTERVALO_CICLO)


    except KeyboardInterrupt:
        # Captura Ctrl+C e encerra o servidor de forma limpa
        print()
        print(_linha_separadora("═"))
        print("  ⛔  Interrupção detectada (Ctrl+C). Encerrando servidor...")
        print(_linha_separadora("═"))

    finally:
        # Garante liberação da porta 102 independente de como o script terminou
        try:
            server.stop()
            print("  ✅ server.stop()    — Porta TCP 102 liberada.")
        except Exception as e:
            print(f"  ⚠️  Erro ao parar servidor: {e}")

        try:
            server.destroy()
            print("  ✅ server.destroy() — Recursos liberados.")
        except Exception as e:
            print(f"  ⚠️  Erro ao destruir servidor: {e}")

        print(_linha_separadora("═"))
        print(f"  Servidor encerrado após {ciclo} ciclos. Até logo! 👋")
        print(_linha_separadora("═"))
        sys.exit(0)


if __name__ == "__main__":
    main()
