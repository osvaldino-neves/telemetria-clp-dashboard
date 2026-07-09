"""
app.py - Camada de Visualização IT (Interface Streamlit)
=========================================================
Dashboard SCADA/HMI em tempo real para monitoramento de CLP Siemens S7-1200/1500.

Funcionalidades:
  - Tentativa automática de conexão com CLP real (plc_comm.py)
  - Fallback automático para simulador (mock_plc.py) se CLP não disponível
  - KPIs em tempo real: Velocidade, Temperatura, Corrente
  - Painel de alarmes críticos com indicadores visuais
  - Gráfico histórico de Temperatura e Corrente (últimos N ciclos)
  - Interface profissional com tema escuro industrial

Execução:
  streamlit run app.py
"""

import time
import logging
from collections import deque
from datetime import datetime
from typing import Union

import pandas as pd
import streamlit as st

# Módulos da camada industrial
from plc_comm import SiemensPLC, PLCData
from mock_plc import MockPLC

# ---------------------------------------------------------------------------
# Configuração da Página Streamlit
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="SCADA Dashboard | CLP Siemens",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# CSS Customizado - Tema Industrial Profissional
# ---------------------------------------------------------------------------
CUSTOM_CSS = """
<style>
    /* === PALETA INDUSTRIAL DARK === */
    :root {
        --bg-primary:      #0d1117;
        --bg-secondary:    #161b22;
        --bg-card:         #1c2331;
        --bg-card-hover:   #222d3a;
        --accent-blue:     #1f6feb;
        --accent-cyan:     #00b4d8;
        --accent-green:    #3fb950;
        --accent-yellow:   #d29922;
        --accent-red:      #f85149;
        --accent-orange:   #e3b341;
        --text-primary:    #e6edf3;
        --text-secondary:  #8b949e;
        --text-muted:      #484f58;
        --border-default:  #30363d;
        --border-active:   #1f6feb;
        --shadow-glow-blue: 0 0 20px rgba(31, 111, 235, 0.3);
        --shadow-glow-red:  0 0 20px rgba(248, 81, 73, 0.4);
        --shadow-glow-green:0 0 15px rgba(63, 185, 80, 0.3);
    }

    /* === BACKGROUND GERAL === */
    .stApp {
        background-color: var(--bg-primary);
        color: var(--text-primary);
    }

    /* Fundo das áreas de conteúdo */
    .block-container {
        padding-top: 1.5rem !important;
        padding-bottom: 2rem !important;
        background-color: transparent;
    }

    /* === SIDEBAR === */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0d1117 0%, #161b22 100%);
        border-right: 1px solid var(--border-default);
    }

    [data-testid="stSidebar"] .stMarkdown h2 {
        color: var(--accent-cyan);
        font-size: 0.85rem;
        letter-spacing: 0.1em;
        text-transform: uppercase;
        font-weight: 700;
    }

    /* === CABEÇALHO DO DASHBOARD === */
    .dashboard-header {
        display: flex;
        align-items: center;
        gap: 14px;
        margin-bottom: 0.5rem;
    }

    .dashboard-title {
        font-family: 'Courier New', monospace;
        font-size: 1.6rem;
        font-weight: 800;
        color: var(--text-primary);
        letter-spacing: 0.05em;
        margin: 0;
    }

    .dashboard-subtitle {
        font-size: 0.78rem;
        color: var(--text-secondary);
        letter-spacing: 0.12em;
        text-transform: uppercase;
        margin: 0;
        font-family: 'Courier New', monospace;
    }

    /* === STATUS BADGE === */
    .status-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        font-family: 'Courier New', monospace;
    }

    .status-real {
        background: rgba(63, 185, 80, 0.15);
        border: 1px solid var(--accent-green);
        color: var(--accent-green);
        box-shadow: var(--shadow-glow-green);
    }

    .status-mock {
        background: rgba(210, 153, 34, 0.15);
        border: 1px solid var(--accent-yellow);
        color: var(--accent-yellow);
    }

    .status-dot {
        width: 7px;
        height: 7px;
        border-radius: 50%;
        display: inline-block;
        animation: pulse-dot 1.5s ease-in-out infinite;
    }

    .dot-green { background-color: var(--accent-green); box-shadow: 0 0 6px var(--accent-green); }
    .dot-yellow { background-color: var(--accent-yellow); }

    @keyframes pulse-dot {
        0%, 100% { opacity: 1; transform: scale(1); }
        50% { opacity: 0.5; transform: scale(0.75); }
    }

    /* === KPI CARDS === */
    .kpi-card {
        background: var(--bg-card);
        border: 1px solid var(--border-default);
        border-radius: 10px;
        padding: 20px 22px;
        position: relative;
        overflow: hidden;
        transition: all 0.25s ease;
        margin-bottom: 1rem;
    }

    .kpi-card::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 3px;
        border-radius: 10px 10px 0 0;
    }

    .kpi-card.blue::before  { background: linear-gradient(90deg, var(--accent-blue), var(--accent-cyan)); }
    .kpi-card.orange::before { background: linear-gradient(90deg, #ff7a00, var(--accent-orange)); }
    .kpi-card.cyan::before   { background: linear-gradient(90deg, var(--accent-cyan), #48cae4); }

    .kpi-label {
        font-size: 0.70rem;
        color: var(--text-secondary);
        letter-spacing: 0.12em;
        text-transform: uppercase;
        font-family: 'Courier New', monospace;
        font-weight: 600;
        margin-bottom: 4px;
    }

    .kpi-value {
        font-size: 2.1rem;
        font-weight: 800;
        font-family: 'Courier New', monospace;
        line-height: 1.1;
        margin: 2px 0;
    }

    .kpi-unit {
        font-size: 0.78rem;
        color: var(--text-secondary);
        font-family: 'Courier New', monospace;
    }

    .kpi-icon {
        position: absolute;
        right: 18px;
        top: 16px;
        font-size: 1.6rem;
        opacity: 0.18;
    }

    .kpi-delta {
        font-size: 0.72rem;
        margin-top: 4px;
        font-family: 'Courier New', monospace;
    }

    .color-blue   { color: var(--accent-blue); }
    .color-orange { color: #ff7a00; }
    .color-cyan   { color: var(--accent-cyan); }

    /* === PAINEL DE ALARMES === */
    .alarm-panel {
        background: var(--bg-card);
        border: 1px solid var(--border-default);
        border-radius: 10px;
        padding: 18px 20px;
        margin-bottom: 1rem;
    }

    .alarm-panel-title {
        font-size: 0.70rem;
        color: var(--text-secondary);
        letter-spacing: 0.12em;
        text-transform: uppercase;
        font-family: 'Courier New', monospace;
        font-weight: 700;
        margin-bottom: 14px;
        padding-bottom: 10px;
        border-bottom: 1px solid var(--border-default);
    }

    .alarm-item {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 10px 14px;
        border-radius: 7px;
        margin-bottom: 8px;
        font-family: 'Courier New', monospace;
        font-size: 0.82rem;
        font-weight: 600;
        transition: all 0.3s ease;
    }

    .alarm-ok {
        background: rgba(63, 185, 80, 0.08);
        border: 1px solid rgba(63, 185, 80, 0.25);
        color: var(--accent-green);
    }

    .alarm-fault {
        background: rgba(248, 81, 73, 0.12);
        border: 1px solid rgba(248, 81, 73, 0.5);
        color: var(--accent-red);
        box-shadow: var(--shadow-glow-red);
        animation: alarm-flash 1s ease-in-out infinite;
    }

    .alarm-warning {
        background: rgba(210, 153, 34, 0.12);
        border: 1px solid rgba(210, 153, 34, 0.5);
        color: var(--accent-orange);
    }

    @keyframes alarm-flash {
        0%, 100% { opacity: 1; }
        50% { opacity: 0.65; }
    }

    .alarm-badge {
        padding: 2px 10px;
        border-radius: 12px;
        font-size: 0.68rem;
        font-weight: 800;
        letter-spacing: 0.06em;
    }

    .badge-ok      { background: rgba(63,185,80,0.2);  color: var(--accent-green); }
    .badge-fault   { background: rgba(248,81,73,0.2);  color: var(--accent-red);   }
    .badge-warning { background: rgba(210,153,34,0.2); color: var(--accent-orange);}

    /* === SEÇÃO DO GRÁFICO === */
    .chart-container {
        background: var(--bg-card);
        border: 1px solid var(--border-default);
        border-radius: 10px;
        padding: 18px 20px;
        margin-bottom: 1rem;
    }

    .chart-title {
        font-size: 0.70rem;
        color: var(--text-secondary);
        letter-spacing: 0.12em;
        text-transform: uppercase;
        font-family: 'Courier New', monospace;
        font-weight: 700;
        margin-bottom: 12px;
        padding-bottom: 10px;
        border-bottom: 1px solid var(--border-default);
    }

    /* === DIVIDER === */
    hr {
        border-color: var(--border-default) !important;
        margin: 0.8rem 0 !important;
    }

    /* === ESTILO DO GRÁFICO STREAMLIT === */
    [data-testid="stVegaLiteChart"] {
        border-radius: 8px;
        overflow: hidden;
    }

    /* === RODAPÉ === */
    .footer-bar {
        background: var(--bg-secondary);
        border: 1px solid var(--border-default);
        border-radius: 8px;
        padding: 8px 16px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-family: 'Courier New', monospace;
        font-size: 0.68rem;
        color: var(--text-muted);
        margin-top: 1rem;
    }

    /* Remove outline padrão do Streamlit */
    .stMetric { display: none !important; }

    /* Ajuste containers do Streamlit */
    div[data-testid="column"] { padding: 0 6px; }

    /* Scrollbar customizada */
    ::-webkit-scrollbar { width: 6px; }
    ::-webkit-scrollbar-track { background: var(--bg-primary); }
    ::-webkit-scrollbar-thumb { background: var(--border-default); border-radius: 3px; }
    ::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }
</style>
"""

# ---------------------------------------------------------------------------
# Configuração do Logger
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("scada_app")


# ---------------------------------------------------------------------------
# Constantes do Dashboard
# ---------------------------------------------------------------------------
MAX_HISTORICO: int = 60       # Pontos máximos no gráfico histórico
INTERVALO_LEITURA: float = 1.0  # Segundos entre cada ciclo de atualização

# Limites de alarme para colorização dos KPIs
TEMP_LIMITE_ALERTA: float = 60.0   # °C - Alerta amarelo
TEMP_LIMITE_CRITICO: float = 75.0  # °C - Alerta vermelho
COR_LIMITE_ALERTA: float = 14.0    # A  - Alerta de sobrecarga


# ---------------------------------------------------------------------------
# Funções auxiliares de renderização
# ---------------------------------------------------------------------------

def _get_temp_color(temp: float) -> str:
    """Retorna a classe CSS de cor baseada no nível de temperatura."""
    if temp >= TEMP_LIMITE_CRITICO:
        return "#f85149"   # Vermelho crítico
    elif temp >= TEMP_LIMITE_ALERTA:
        return "#e3b341"   # Amarelo de alerta
    return "#00b4d8"       # Ciano normal


def _get_cor_color(corrente: float) -> str:
    """Retorna a classe CSS de cor baseada no nível de corrente."""
    if corrente >= COR_LIMITE_ALERTA:
        return "#f85149"
    return "#00b4d8"


def render_kpi_card(
    label: str,
    value: float,
    unit: str,
    icon: str,
    color_class: str,
    value_color: str,
    delta_text: str = "",
) -> str:
    """Gera o HTML de um card KPI individual."""
    delta_html = f'<div class="kpi-delta" style="color:{value_color};">{delta_text}</div>' if delta_text else ""
    return f"""
    <div class="kpi-card {color_class}">
        <div class="kpi-icon">{icon}</div>
        <div class="kpi-label">{label}</div>
        <div class="kpi-value" style="color:{value_color};">{value:,.1f}</div>
        <div class="kpi-unit">{unit}</div>
        {delta_html}
    </div>
    """


def render_alarm_item(
    label: str,
    icon_ok: str,
    icon_fault: str,
    is_ok: bool,
    msg_ok: str,
    msg_fault: str,
    badge_ok: str = "NORMAL",
    badge_fault: str = "FALHA",
    fault_is_warning: bool = False,
) -> str:
    """Gera o HTML de um item de alarme."""
    if is_ok:
        css_class = "alarm-ok"
        badge_class = "badge-ok"
        icon = icon_ok
        msg = msg_ok
        badge_text = badge_ok
    elif fault_is_warning:
        css_class = "alarm-warning"
        badge_class = "badge-warning"
        icon = icon_fault
        msg = msg_fault
        badge_text = badge_fault
    else:
        css_class = "alarm-fault"
        badge_class = "badge-fault"
        icon = icon_fault
        msg = msg_fault
        badge_text = badge_fault

    return f"""
    <div class="alarm-item {css_class}">
        <span>{icon}&nbsp;&nbsp;{msg}</span>
        <span class="alarm-badge {badge_class}">{badge_text}</span>
    </div>
    """


# ---------------------------------------------------------------------------
# Inicialização do Estado da Sessão Streamlit
# ---------------------------------------------------------------------------

def _init_session_state() -> None:
    """Inicializa variáveis no st.session_state se ainda não existirem."""
    if "plc" not in st.session_state:
        st.session_state.plc = None
    if "modo_simulacao" not in st.session_state:
        st.session_state.modo_simulacao = False
    if "historico_temp" not in st.session_state:
        st.session_state.historico_temp = deque(maxlen=MAX_HISTORICO)
    if "historico_cor" not in st.session_state:
        st.session_state.historico_cor = deque(maxlen=MAX_HISTORICO)
    if "historico_tempo" not in st.session_state:
        st.session_state.historico_tempo = deque(maxlen=MAX_HISTORICO)
    if "ciclo_count" not in st.session_state:
        st.session_state.ciclo_count = 0
    if "ultima_leitura" not in st.session_state:
        st.session_state.ultima_leitura = None
    if "ip_plc" not in st.session_state:
        st.session_state.ip_plc = "192.168.0.1"
    if "msg_conexao" not in st.session_state:
        st.session_state.msg_conexao = ""


def _connect_plc(ip: str) -> Union[SiemensPLC, MockPLC]:
    """
    Tenta conectar ao CLP real. Em caso de falha, instancia o MockPLC.

    Args:
        ip: Endereço IP do CLP Siemens.

    Returns:
        Instância de SiemensPLC (real) ou MockPLC (simulação).
    """
    try:
        ip = ip.strip()
        logger.info(f"Iniciando tentativa de conexão com CLP em {ip}...")
        port = 1102 if ip in ["127.0.0.1", "localhost"] else 102
        plc_real = SiemensPLC(ip=ip, rack=0, slot=1, port=port)
        if plc_real.connect():
            st.session_state.modo_simulacao = False
            st.session_state.msg_conexao = f"✅ CLP Siemens conectado em {ip}"
            logger.info("Conexão com CLP REAL estabelecida.")
            return plc_real
        else:
            raise ConnectionError(plc_real.last_error or "connect() retornou False.")
    except Exception as exc:
        logger.warning(f"CLP real indisponível ({exc}). Comutando para MockPLC.")
        mock = MockPLC()
        mock.connect()
        st.session_state.modo_simulacao = True
        st.session_state.msg_conexao = (
            f"⚠️ CLP em {ip} indisponível (Erro: {exc}). "
            "Modo simulação ativo (dados artificiais)."
        )
        return mock


# ---------------------------------------------------------------------------
# Sidebar - Configurações e Controle
# ---------------------------------------------------------------------------

def render_sidebar() -> None:
    """Renderiza o painel lateral de configurações do dashboard."""
    with st.sidebar:
        st.markdown("---")
        st.markdown("## ⚙️ CONFIGURAÇÃO")

        st.markdown("**Endereço IP do CLP**")
        ip_input = st.text_input(
            "IP",
            value=st.session_state.ip_plc,
            placeholder="ex: 192.168.0.1",
            label_visibility="collapsed",
        )

        col_a, col_b = st.columns(2)
        with col_a:
            if st.button("🔗 Conectar", use_container_width=True):
                st.session_state.ip_plc = ip_input
                st.session_state.plc = _connect_plc(ip_input)
                st.session_state.historico_temp.clear()
                st.session_state.historico_cor.clear()
                st.session_state.historico_tempo.clear()
                st.session_state.ciclo_count = 0

        with col_b:
            if st.button("🔌 Desconectar", use_container_width=True):
                if st.session_state.plc:
                    st.session_state.plc.disconnect()
                st.session_state.plc = None
                st.session_state.modo_simulacao = False
                st.session_state.msg_conexao = "Desconectado pelo usuário."

        if st.session_state.msg_conexao:
            st.info(st.session_state.msg_conexao, icon="ℹ️")

        st.markdown("---")
        st.markdown("## 📊 PARÂMETROS")

        intervalo = st.slider(
            "Intervalo de Atualização (s)",
            min_value=0.5,
            max_value=5.0,
            value=INTERVALO_LEITURA,
            step=0.5,
            help="Define a taxa de atualização dos dados em tela.",
        )

        n_pontos = st.slider(
            "Pontos no Histórico",
            min_value=10,
            max_value=120,
            value=MAX_HISTORICO,
            step=10,
            help="Número de amostras exibidas no gráfico temporal.",
        )

        st.markdown("---")
        st.markdown("## 🌡️ LIMITES DE ALARME")
        st.markdown(f"**Temp. Alerta:** `{TEMP_LIMITE_ALERTA}°C`")
        st.markdown(f"**Temp. Crítica:** `{TEMP_LIMITE_CRITICO}°C`")
        st.markdown(f"**Corrente Sobrecarga:** `{COR_LIMITE_ALERTA}A`")

        st.markdown("---")
        st.markdown("## 📡 PROTOCOLO")
        st.markdown("""
        ```
        Protocolo : S7Comm
        Porta TCP  : 102
        DB Lido    : DB10
        Bytes      : 14
        Offsets:
          Vel  → 0  (REAL)
          Temp → 4  (REAL)
          Cor  → 8  (REAL)
          Flags→ 12 (BYTE)
            bit0 = Disjuntor_OK
            bit1 = Emergencia
        ```
        """)

        st.markdown("---")
        st.caption("🏭 SCADA Dashboard v1.0")
        st.caption("Siemens S7-1200/1500 | python-snap7")

    return intervalo, n_pontos


# ---------------------------------------------------------------------------
# Main - Loop principal do Dashboard
# ---------------------------------------------------------------------------

def main() -> None:
    """Ponto de entrada principal do dashboard SCADA."""

    # Injeta CSS customizado
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

    # Inicializa estado da sessão
    _init_session_state()

    # Renderiza sidebar e captura parâmetros configurados
    intervalo, n_pontos = render_sidebar()

    # --- CABEÇALHO ---
    header_col, status_col = st.columns([3, 1])

    with header_col:
        st.markdown(
            """
            <div class="dashboard-header">
                <div>
                    <div class="dashboard-title">⚙️ SISTEMA SUPERVISÓRIO SCADA</div>
                    <div class="dashboard-subtitle">
                        Telemetria em Tempo Real · CLP Siemens S7-1200/1500 · Protocolo S7Comm
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with status_col:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.session_state.plc is None:
            st.markdown(
                '<div class="status-badge" style="background:rgba(72,79,88,0.2);'
                'border:1px solid #484f58;color:#8b949e;">'
                '<span class="status-dot" style="background:#484f58;animation:none;"></span>'
                'OFFLINE</div>',
                unsafe_allow_html=True,
            )
        elif st.session_state.modo_simulacao:
            st.markdown(
                '<div class="status-badge status-mock">'
                '<span class="status-dot dot-yellow"></span>'
                'MODO SIMULAÇÃO</div>',
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                '<div class="status-badge status-real">'
                '<span class="status-dot dot-green"></span>'
                'CLP ONLINE</div>',
                unsafe_allow_html=True,
            )

    st.markdown("<hr>", unsafe_allow_html=True)

    # --- Se não há PLC instanciado, exibe tela de boas-vindas ---
    if st.session_state.plc is None:
        st.markdown("<br>", unsafe_allow_html=True)
        st.info(
            "**Painel inativo.** Use o menu lateral para configurar o IP do CLP e "
            "iniciar a conexão. O sistema tentará conectar ao hardware real; "
            "em caso de falha, comutará automaticamente para o **modo simulação**.",
            icon="ℹ️",
        )

        # Botão de acesso rápido à simulação
        st.markdown("<br>", unsafe_allow_html=True)
        col_demo, _, _ = st.columns([1, 2, 1])
        with col_demo:
            if st.button("▶️  Iniciar Simulação Agora", use_container_width=True, type="primary"):
                st.session_state.plc = _connect_plc("127.0.0.1")
                st.rerun()
        return  # Encerra e aguarda interação

    # ---------------------------------------------------------------------------
    # LOOP DE ATUALIZAÇÃO SCADA
    # ---------------------------------------------------------------------------

    # Containers reutilizáveis (evitam re-render completo a cada ciclo)
    status_container = st.empty()
    kpi_container = st.empty()
    alarm_container = st.empty()
    chart_container = st.empty()
    footer_container = st.empty()

    while True:
        # --- Leitura do CLP (real ou mock) ---
        data: PLCData = st.session_state.plc.read_data()

        if data is None:
            with status_container.container():
                st.error(
                    "❌ Falha na leitura do CLP. Verifique a conexão de rede ou reinicie o sistema.",
                    icon="🚨",
                )
            time.sleep(intervalo)
            st.rerun()

        # Atualiza histórico
        agora = datetime.now().strftime("%H:%M:%S")
        st.session_state.historico_temp.append(data.temperatura)
        st.session_state.historico_cor.append(data.corrente)
        st.session_state.historico_tempo.append(agora)
        st.session_state.ciclo_count += 1
        st.session_state.ultima_leitura = agora

        # Limita histórico ao tamanho configurado
        while len(st.session_state.historico_temp) > n_pontos:
            st.session_state.historico_temp.popleft()
            st.session_state.historico_cor.popleft()
            st.session_state.historico_tempo.popleft()

        # --- AVISO DE MODO SIMULAÇÃO ---
        if st.session_state.modo_simulacao:
            status_container.warning(
                "⚠️ **Modo Simulação Ativo** — Dados gerados artificialmente pelo MockPLC. "
                "Configure o IP correto e clique em **Conectar** para usar hardware real.",
                icon="🔬",
            )
        else:
            status_container.success(
                f"✅ **CLP Siemens Online** — Leitura via S7Comm do DB10 | "
                f"Ciclo #{st.session_state.ciclo_count}",
                icon="🏭",
            )

        # === KPI CARDS ===
        temp_color = _get_temp_color(data.temperatura)
        cor_color = _get_cor_color(data.corrente)

        with kpi_container.container():
            col1, col2, col3 = st.columns(3)

            with col1:
                delta_vel = ""
                st.markdown(
                    render_kpi_card(
                        label="VELOCIDADE DO MOTOR",
                        value=data.velocidade,
                        unit="RPM",
                        icon="⚡",
                        color_class="blue",
                        value_color="#1f6feb",
                        delta_text="Motor Principal",
                    ),
                    unsafe_allow_html=True,
                )

            with col2:
                temp_label = "TEMPERATURA"
                if data.temperatura >= TEMP_LIMITE_CRITICO:
                    temp_label = "⚠ TEMPERATURA — NÍVEL CRÍTICO"
                elif data.temperatura >= TEMP_LIMITE_ALERTA:
                    temp_label = "⚡ TEMPERATURA — ALERTA"

                st.markdown(
                    render_kpi_card(
                        label=temp_label,
                        value=data.temperatura,
                        unit="°C",
                        icon="🌡",
                        color_class="orange",
                        value_color=temp_color,
                        delta_text=f"Limite Alerta: {TEMP_LIMITE_ALERTA}°C | Crítico: {TEMP_LIMITE_CRITICO}°C",
                    ),
                    unsafe_allow_html=True,
                )

            with col3:
                cor_label = "CORRENTE ELÉTRICA"
                if data.corrente >= COR_LIMITE_ALERTA:
                    cor_label = "⚡ CORRENTE — SOBRECARGA"

                st.markdown(
                    render_kpi_card(
                        label=cor_label,
                        value=data.corrente,
                        unit="A",
                        icon="⚡",
                        color_class="cyan",
                        value_color=cor_color,
                        delta_text=f"Nominal: 12.5A | Limite: {COR_LIMITE_ALERTA}A",
                    ),
                    unsafe_allow_html=True,
                )

        # === PAINEL DE ALARMES ===
        # Usa st.columns() nativo para o layout de 2 colunas — o Streamlit
        # sanitiza CSS como display:grid, por isso não usamos HTML puro para layout.
        # Cada render_alarm_item() retorna um <div>...</div> completo e independente.
        temp_warn = TEMP_LIMITE_ALERTA <= data.temperatura < TEMP_LIMITE_CRITICO

        with alarm_container.container():
            # Título do painel — elemento HTML auto-fechado, sem wrapper externo
            st.markdown(
                '<p style="font-size:0.70rem;color:#8b949e;letter-spacing:0.12em;'
                'text-transform:uppercase;font-family:Courier New,monospace;font-weight:700;'
                'margin:0 0 10px 0;padding-bottom:10px;border-bottom:1px solid #30363d;">'
                '🚨 ALARMES E EVENTOS CRÍTICOS — MONITORAMENTO EM TEMPO REAL'
                '</p>',
                unsafe_allow_html=True,
            )

            # Linha 1: Disjuntor | Emergência
            col_a1, col_a2 = st.columns(2)
            with col_a1:
                st.markdown(
                    render_alarm_item(
                        label="Disjuntor Principal",
                        icon_ok="🟢", icon_fault="🔴",
                        is_ok=data.disjuntor_ok,
                        msg_ok="Disjuntor Principal — Circuito Fechado",
                        msg_fault="Disjuntor Principal — TRIP / CIRCUITO ABERTO",
                        badge_ok="NORMAL", badge_fault="TRIP",
                        fault_is_warning=False,
                    ),
                    unsafe_allow_html=True,
                )
            with col_a2:
                st.markdown(
                    render_alarm_item(
                        label="Botão de Emergência",
                        icon_ok="🟢", icon_fault="🆘",
                        is_ok=not data.emergencia_ativa,
                        msg_ok="Emergência — Sistema Operacional",
                        msg_fault="PARADA DE EMERGÊNCIA ATIVADA — E-STOP PRESSIONADO",
                        badge_ok="LIBERADO", badge_fault="E-STOP",
                        fault_is_warning=False,
                    ),
                    unsafe_allow_html=True,
                )

            # Linha 2: Temperatura | Corrente
            col_a3, col_a4 = st.columns(2)
            with col_a3:
                st.markdown(
                    render_alarm_item(
                        label="Temperatura",
                        icon_ok="🟢",
                        icon_fault="🌡" if temp_warn else "🔥",
                        is_ok=data.temperatura < TEMP_LIMITE_ALERTA,
                        msg_ok=f"Temperatura OK — {data.temperatura}°C",
                        msg_fault=(
                            f"Temperatura ELEVADA — {data.temperatura}°C"
                            if temp_warn
                            else f"Temperatura CRÍTICA — {data.temperatura}°C — RISCO DE DANO"
                        ),
                        badge_ok="NORMAL",
                        badge_fault="ALERTA" if temp_warn else "CRÍTICO",
                        fault_is_warning=temp_warn,
                    ),
                    unsafe_allow_html=True,
                )
            with col_a4:
                st.markdown(
                    render_alarm_item(
                        label="Corrente",
                        icon_ok="🟢", icon_fault="⚡",
                        is_ok=data.corrente < COR_LIMITE_ALERTA,
                        msg_ok=f"Corrente OK — {data.corrente}A",
                        msg_fault=f"SOBRECARGA ELÉTRICA — {data.corrente}A — Verifique acionamento",
                        badge_ok="NORMAL", badge_fault="SOBRECARGA",
                        fault_is_warning=True,
                    ),
                    unsafe_allow_html=True,
                )

        # === GRÁFICO HISTÓRICO ===
        # O título e o gráfico ficam dentro de um container nativo do Streamlit
        # para evitar o problema de div aberta/fechada em chamadas separadas.
        with chart_container.container():
            st.markdown(
                '<div class="chart-title" style="'
                'font-size:0.70rem;color:#8b949e;letter-spacing:0.12em;'
                'text-transform:uppercase;font-family:Courier New,monospace;'
                'font-weight:700;margin-bottom:8px;padding-bottom:10px;'
                'border-bottom:1px solid #30363d;">'
                '📈 HISTÓRICO TEMPORAL — TEMPERATURA (°C) &amp; CORRENTE (A)'
                '</div>',
                unsafe_allow_html=True,
            )

            if len(st.session_state.historico_temp) > 1:
                df_historico = pd.DataFrame({
                    "Tempo": list(st.session_state.historico_tempo),
                    "Temperatura (°C)": list(st.session_state.historico_temp),
                    "Corrente (A)": list(st.session_state.historico_cor),
                })

                # Converte para formato longo (tidy) para uso no gráfico Vega-Lite
                df_tidy = df_historico.melt(
                    id_vars=["Tempo"],
                    value_vars=["Temperatura (°C)", "Corrente (A)"],
                    var_name="Variável",
                    value_name="Valor",
                )

                # Gráfico Vega-Lite com tema escuro
                vega_spec = {
                    "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
                    "background": "transparent",
                    "data": {"values": df_tidy.to_dict(orient="records")},
                    "mark": {
                        "type": "line",
                        "point": {"filled": True, "size": 40},
                        "interpolate": "monotone",
                        "strokeWidth": 2,
                    },
                    "encoding": {
                        "x": {
                            "field": "Tempo",
                            "type": "ordinal",
                            "title": "Hora da Leitura",
                            "axis": {
                                "labelColor": "#8b949e",
                                "titleColor": "#8b949e",
                                "gridColor": "#21262d",
                                "labelAngle": -30,
                                "labelFontSize": 10,
                                "labelLimit": 60,
                            },
                        },
                        "y": {
                            "field": "Valor",
                            "type": "quantitative",
                            "title": "Valor da Variável",
                            "axis": {
                                "labelColor": "#8b949e",
                                "titleColor": "#8b949e",
                                "gridColor": "#21262d",
                            },
                        },
                        "color": {
                            "field": "Variável",
                            "type": "nominal",
                            "scale": {
                                "domain": ["Temperatura (°C)", "Corrente (A)"],
                                "range": ["#ff7a00", "#00b4d8"],
                            },
                            "legend": {
                                "labelColor": "#e6edf3",
                                "titleColor": "#8b949e",
                                "orient": "top-right",
                                "labelFontSize": 12,
                            },
                        },
                        "tooltip": [
                            {"field": "Tempo", "title": "Horário"},
                            {"field": "Variável"},
                            {"field": "Valor", "format": ".2f"},
                        ],
                    },
                    "config": {
                        "view": {"stroke": "transparent"},
                        "axis": {"domainColor": "#30363d"},
                    },
                    "width": "container",
                    "height": 260,
                }

                st.vega_lite_chart(df_tidy, vega_spec, use_container_width=True)
            else:
                st.caption("Aguardando dados suficientes para renderizar o gráfico...")

        # === RODAPÉ DE TELEMETRIA ===
        modo_txt = "SIMULAÇÃO (MockPLC)" if st.session_state.modo_simulacao else "CLP REAL (S7Comm)"
        footer_container.markdown(
            f"""
            <div class="footer-bar">
                <span>🏭 Sistema Supervisório SCADA · Siemens S7-1200/1500</span>
                <span>Modo: {modo_txt}</span>
                <span>Ciclo #{st.session_state.ciclo_count} · Última Leitura: {agora}</span>
                <span>Intervalo: {intervalo}s · Histórico: {len(st.session_state.historico_temp)} pts</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Aguarda antes do próximo ciclo
        time.sleep(intervalo)
        st.rerun()


# ---------------------------------------------------------------------------
# Ponto de entrada
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    main()
