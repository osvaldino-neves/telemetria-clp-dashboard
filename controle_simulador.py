"""
controle_simulador.py - Painel de Controle do Simulador CLP
============================================================
Interface Streamlit para ajustar em tempo real os parâmetros do
simulador de CLP (simulador_servidor_clp.py) via arquivo JSON compartilhado.
"""

import json
from pathlib import Path
from datetime import datetime
import streamlit as st

# ---------------------------------------------------------------------------
# Configuração da Página
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Controle do Simulador CLP",
    page_icon="🎛️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------
CONFIG_FILE = Path(__file__).parent / "sim_config.json"

DEFAULTS: dict = {
    "vel_nominal": 1500.0,
    "vel_ruido": 15.0,
    "temp_inicial": 65.0,
    "temp_limite_pico": 85.0,
    "cor_nominal": 120.0,
    "cor_ruido": 5.0,
    "cor_pico": 200.0,
    "prob_falha": 0.05,
    "tempo_parada": 5,
    "forcar_trip_disjuntor": False,
    "forcar_emergencia": False,
    "forcar_superaquecimento": False,
}

# ---------------------------------------------------------------------------
# Funções de I/O do arquivo de configuração
# ---------------------------------------------------------------------------

def ler_config() -> dict:
    """Lê o sim_config.json. Se não existir ou estiver corrompido, retorna defaults."""
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            for k, v in DEFAULTS.items():
                cfg.setdefault(k, v)
            return cfg
    except Exception:
        pass
    return DEFAULTS.copy()

def salvar_config(cfg: dict) -> bool:
    """Salva o dicionário de configuração no sim_config.json."""
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        st.error(f"Erro ao salvar configuração: {e}")
        return False

def resetar_config() -> dict:
    """Reseta para os valores padrão e salva."""
    cfg = DEFAULTS.copy()
    salvar_config(cfg)
    return cfg

# ---------------------------------------------------------------------------
# Inicialização do estado da sessão
# ---------------------------------------------------------------------------
if "cfg" not in st.session_state:
    st.session_state.cfg = ler_config()
if "ultimo_save" not in st.session_state:
    st.session_state.ultimo_save = ""

# Lê do disco para comparar com o estado atual e mostrar preview
cfg_atual_disk = ler_config()

# ---------------------------------------------------------------------------
# CABEÇALHO
# ---------------------------------------------------------------------------
col_title, col_status, col_reset = st.columns([3, 1.5, 1])

with col_title:
    st.title("🎛️ Controle do Simulador")
    st.caption("Ajuste em tempo real os parâmetros do processo industrial via `sim_config.json`.")

with col_status:
    st.write("")
    if st.session_state.ultimo_save:
        st.success(f"✅ Sincronizado às {st.session_state.ultimo_save}")

with col_reset:
    st.write("")
    if st.button("🔄 Resetar Padrões", width="stretch"):
        st.session_state.cfg = resetar_config()
        st.session_state.ultimo_save = datetime.now().strftime("%H:%M:%S")
        st.rerun()

st.divider()

# ---------------------------------------------------------------------------
# LAYOUT PRINCIPAL — 2 Colunas (Configurações vs Eventos)
# ---------------------------------------------------------------------------
col_config, col_events = st.columns([1.5, 1], gap="large")

cfg = st.session_state.cfg

# ============================================================
# COLUNA ESQUERDA — Parâmetros do Processo (Formulário)
# ============================================================
with col_config:
    st.subheader("⚙️ Parâmetros Operacionais")
    st.write("Ajuste o comportamento contínuo da máquina.")
    
    with st.form("config_form", border=True):
        
        # --- Motor ---
        st.markdown("**⚡ Motor Principal**")
        c1, c2 = st.columns(2)
        with c1:
            nova_vel_nominal = st.slider(
                "RPM Nominal", 500.0, 3600.0, float(cfg["vel_nominal"]), 50.0,
                help="Velocidade base do motor em RPM."
            )
        with c2:
            nova_vel_ruido = st.slider(
                "Oscilação (RPM)", 0.0, 100.0, float(cfg["vel_ruido"]), 1.0,
                help="Variação em torno do valor nominal."
            )
        st.caption(f"↳ Variação em tempo real: **{nova_vel_nominal - nova_vel_ruido:.0f}** a **{nova_vel_nominal + nova_vel_ruido:.0f} RPM**")
        st.divider()
        
        # --- Temperatura ---
        st.markdown("**🌡️ Mancal**")
        c3, c4 = st.columns(2)
        with c3:
            nova_temp_inicial = st.slider(
                "Temperatura Base (°C)", 20.0, 80.0, float(cfg["temp_inicial"]), 1.0,
                help="Temperatura de repouso/partida do mancal."
            )
        with c4:
            nova_temp_pico = st.slider(
                "Limite para Pico (°C)", 60.0, 120.0, float(cfg["temp_limite_pico"]), 1.0,
                help="Temperatura a partir da qual ocorre sobrecarga severa na corrente."
            )
        st.divider()
        
        # --- Corrente ---
        st.markdown("**🔌 Acionamento (Corrente)**")
        c5, c6 = st.columns(2)
        with c5:
            nova_cor_nominal = st.slider(
                "Corrente Nominal (A)", 10.0, 500.0, float(cfg["cor_nominal"]), 5.0
            )
            nova_cor_ruido = st.slider(
                "Oscilação Corrente (A)", 0.0, 30.0, float(cfg["cor_ruido"]), 0.5
            )
        with c6:
            nova_cor_pico = st.slider(
                "Pico Corrente (Sobrecarga)", 50.0, 1000.0, float(cfg["cor_pico"]), 10.0,
                help="Amperagem quando atinge a temperatura limite de pico."
            )
        st.caption(f"↳ Operação normal: **{nova_cor_nominal - nova_cor_ruido:.0f}** a **{nova_cor_nominal + nova_cor_ruido:.0f} A**")
        st.divider()
        
        # --- Falhas Aleatórias ---
        st.markdown("**🎲 Falhas Aleatórias (MTBF)**")
        c7, c8 = st.columns(2)
        with c7:
            nova_prob = st.slider(
                "Chance de Falha/Ciclo (%)", 0.0, 50.0, float(cfg["prob_falha"]) * 100, 0.5,
                help="Probabilidade de desarme a cada 1 segundo. 0% desativa falhas aleatórias."
            )
        with c8:
            novo_tempo_parada = st.slider(
                "Tempo Parado (s)", 1, 30, int(cfg["tempo_parada"]), 1,
                help="Duração de um trip/e-stop antes de religar automaticamente."
            )

        # --- Botão Salvar ---
        st.write("")
        submitted = st.form_submit_button("💾 APLICAR PARÂMETROS AO SIMULADOR", type="primary", width="stretch")
        if submitted:
            novo_cfg = {
                "vel_nominal": nova_vel_nominal,
                "vel_ruido": nova_vel_ruido,
                "temp_inicial": nova_temp_inicial,
                "temp_limite_pico": nova_temp_pico,
                "cor_nominal": nova_cor_nominal,
                "cor_ruido": nova_cor_ruido,
                "cor_pico": nova_cor_pico,
                "prob_falha": round(nova_prob / 100, 4),
                "tempo_parada": novo_tempo_parada,
                # Preserva flags de evento manual do disco
                "forcar_trip_disjuntor": cfg_atual_disk.get("forcar_trip_disjuntor", False),
                "forcar_emergencia": cfg_atual_disk.get("forcar_emergencia", False),
                "forcar_superaquecimento": cfg_atual_disk.get("forcar_superaquecimento", False),
            }
            if salvar_config(novo_cfg):
                st.session_state.cfg = novo_cfg
                st.session_state.ultimo_save = datetime.now().strftime("%H:%M:%S")
                st.rerun()

# ============================================================
# COLUNA DIREITA — Eventos Manuais e Preview
# ============================================================
with col_events:
    st.subheader("🆘 Eventos Manuais")
    st.write("Força uma falha imediata no próximo ciclo do simulador.")
    
    with st.container(border=True):
        st.markdown("**Injetar Falha Crítica**")
        if st.button("⚡ Forçar Trip Disjuntor", width="stretch"):
            cfg_atual_disk["forcar_trip_disjuntor"] = True
            cfg_atual_disk["forcar_emergencia"] = False
            cfg_atual_disk["forcar_superaquecimento"] = False
            salvar_config(cfg_atual_disk)
            st.toast("⚡ Trip de Disjuntor forçado!", icon="⚡")
            
        if st.button("🆘 Forçar E-Stop", width="stretch"):
            cfg_atual_disk["forcar_emergencia"] = True
            cfg_atual_disk["forcar_trip_disjuntor"] = False
            cfg_atual_disk["forcar_superaquecimento"] = False
            salvar_config(cfg_atual_disk)
            st.toast("🆘 Emergência E-Stop forçada!", icon="🆘")

        if st.button("🌡️ Forçar Superaquecimento", width="stretch"):
            cfg_atual_disk["forcar_superaquecimento"] = True
            cfg_atual_disk["forcar_trip_disjuntor"] = False
            cfg_atual_disk["forcar_emergencia"] = False
            salvar_config(cfg_atual_disk)
            st.toast("🌡️ Superaquecimento forçado!", icon="🌡️")
            
        st.divider()
        st.markdown("**Recuperação**")
        if st.button("✅ Normalizar Sistema", width="stretch", type="primary"):
            cfg_atual_disk["forcar_trip_disjuntor"] = False
            cfg_atual_disk["forcar_emergencia"] = False
            cfg_atual_disk["forcar_superaquecimento"] = False
            salvar_config(cfg_atual_disk)
            st.toast("✅ Sistema normalizado!", icon="✅")

    st.write("")
    st.subheader("📄 Arquivo de Estado Atual")
    st.write("Espelho do `sim_config.json`.")
    with st.container(border=True):
        st.json(cfg_atual_disk, expanded=False)
