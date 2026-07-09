# 🏭 Sistema Supervisório SCADA — CLP Siemens S7-1200/1500

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35%2B-red?logo=streamlit)](https://streamlit.io)
[![snap7](https://img.shields.io/badge/python--snap7-1.3%2B-orange)](https://python-snap7.readthedocs.io)
[![Pandas](https://img.shields.io/badge/Pandas-2.0%2B-green?logo=pandas)](https://pandas.pydata.org)
[![Indústria 4.0](https://img.shields.io/badge/Indústria-4.0-blueviolet)](https://www.industry40.com)

> **Projeto de portfólio** demonstrando integração **IT/OT** em ambiente de Indústria 4.0.  
> Dashboard SCADA em tempo real com comunicação industrial via protocolo **S7Comm** para CLPs Siemens.

---

## 📐 Arquitetura do Sistema

```
┌─────────────────────────────────────────────────────────────────────────┐
│                      CAMADA IT (Information Technology)                 │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                       app.py (Streamlit)                         │  │
│  │  • Dashboard SCADA com tema dark industrial                       │  │
│  │  • KPIs em tempo real (Velocidade, Temp, Corrente)                │  │
│  │  • Painel de Alarmes Críticos (Disjuntor, E-Stop)                 │  │
│  │  • Gráfico histórico (Pandas + Vega-Lite)                         │  │
│  └───────────────────────────────────────────────────────────────────┘  │
│        │ Fallback automático              │ Conexão primária             │
│  ┌─────▼──────────┐         ┌────────────▼────────────────────────┐    │
│  │  mock_plc.py   │         │           plc_comm.py               │    │
│  │  (Fallback SW) │         │      (Comunicação S7Comm)           │    │
│  │  Sem servidor  │         │      snap7.client.Client()          │    │
│  └────────────────┘         └────────────────┬────────────────────┘    │
└────────────────────────────────────────────── │ ────────────────────────┘
                                                │ TCP:102 / S7Comm
┌───────────────────────────────────────────────▼────────────────────────┐
│                      CAMADA OT (Operational Technology)                 │
│                                                                         │
│   ┌─────────────────────────────────┐  OU  ┌─────────────────────────┐ │
│   │  simulador_servidor_clp.py      │      │  CLP Siemens S7-1200/   │ │
│   │  snap7.Server() | TCP:102       │      │  S7-1500 (Hardware Real)│ │
│   │  DB10 com dados de telemetria   │      │  TIA Portal / PLCSIM    │ │
│   └─────────────────────────────────┘      └─────────────────────────┘ │
│                                                                         │
│   Mapa de Memória — DB10 (14 bytes):                                    │
│     Offset  0 → Velocidade_Motor   (REAL)  : RPM                       │
│     Offset  4 → Temperatura_Mancal (REAL)  : °C                        │
│     Offset  8 → Corrente_Fase      (REAL)  : A                         │
│     Offset 12 → Disjuntor_OK       (BOOL / bit 0)                      │
│     Offset 12 → Emergencia_Ativa   (BOOL / bit 1)                      │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 🗂️ Estrutura do Projeto

```
telemetria-clp-dashboard/
│
├── simulador_servidor_clp.py  # Servidor CLP simulado (snap7.Server / TCP:102)
├── plc_comm.py                # Camada OT — Cliente S7Comm via python-snap7
├── mock_plc.py                # Fallback SW — Simulador sem servidor/rede
├── app.py                     # Camada IT — Dashboard SCADA em Streamlit
├── requirements.txt           # Dependências do projeto
└── README.md                  # Documentação (este arquivo)
```

---

## ⚡ Tecnologias Utilizadas

| Tecnologia | Versão | Função |
|---|---|---|
| **Python** | 3.10+ | Linguagem principal |
| **Streamlit** | 1.35+ | Interface SCADA web em tempo real |
| **python-snap7** | 1.3+ | Cliente e Servidor S7Comm (IT/OT) |
| **Pandas** | 2.0+ | Manipulação de dados históricos |
| **ctypes** | stdlib | Buffer de memória compartilhada do servidor |
| **Vega-Lite** | (via Streamlit) | Gráfico temporal responsivo |

---

## 🚀 Instalação

### 1. Clonar o repositório
```bash
git clone https://github.com/seu-usuario/telemetria-clp-dashboard.git
cd telemetria-clp-dashboard
```

### 2. Criar e ativar ambiente virtual

**Windows (PowerShell):**
```powershell
# Habilitar scripts (se necessário, apenas uma vez)
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

python -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependências
```bash
pip install -r requirements.txt
```

---

## ▶️ Modos de Operação

O projeto suporta **3 modos de operação**, do mais simples ao mais completo:

---

### 🔬 Modo 1 — Fallback Puro (sem rede, sem servidor)

Ideal para demonstração rápida. Não requer nenhum servidor rodando.

```bash
streamlit run app.py
```
Na tela inicial, clique em **"▶️ Iniciar Simulação Agora"**.  
O `MockPLC` gera dados diretamente na memória do processo Python — sem rede.

---

### 🖥️ Modo 2 — Servidor Local Simulado *(mais realista para portfólio)*

Abre **dois terminais** e simula a comunicação S7Comm real via TCP:

**Terminal 1 — Servidor CLP:**
```bash
python simulador_servidor_clp.py
```
Você verá no terminal a injeção de dados em tempo real:
```
══════════════════════════════════════════════════════════════════════
  ⚙️  SERVIDOR CLP SIEMENS SIMULADO  |  snap7.Server  |  TCP:102
══════════════════════════════════════════════════════════════════════
  [16:42:01] Ciclo #0001  │  Vel:  1498.3 RPM  │  Temp:  65.4°C  │  Cor:  119.2A  │  Disj: ✅ FECHADO  │  Emg: 🟢 NORMAL
  [16:42:02] Ciclo #0002  │  Vel:  1502.7 RPM  │  Temp:  65.7°C  │  Cor:  122.1A  │  Disj: ✅ FECHADO  │  Emg: 🟢 NORMAL
  !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
  [16:42:07] Ciclo #0007  │  Vel:     0.0 RPM  │  Temp:  66.1°C  │  Cor:    0.0A  │  Disj: ❌ ABERTO   │  Emg: 🟢 NORMAL  ⚡ TRIP DO DISJUNTOR!
  !!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!
  [16:42:13] ✅ Sistema restaurado. Retomando operação normal...
```

**Terminal 2 — Dashboard:**
```bash
streamlit run app.py
```
Na sidebar, configure **IP = `127.0.0.1`** e clique em **Conectar**.

> O dashboard lerá os dados reais do servidor via S7Comm — comunicação industrial completa!

---

### 🏭 Modo 3 — CLP Siemens Real (Hardware físico)

Requer CLP S7-1200 ou S7-1500 com TIA Portal / PLCSIM:

1. Configure o DB10 no TIA Portal com os offsets do mapa de memória
2. Habilite PUT/GET nos parâmetros de proteção da CPU
3. No dashboard, configure o IP real do CLP na sidebar
4. Clique em **Conectar**

---

## 🗺️ Mapa de Memória — DB10

| Variável | Tipo S7 | Offset | Bits | Simulador: Range |
|---|---|---|---|---|
| Velocidade_Motor | REAL | 0 | 0–31 | ~1500 RPM ± 15 |
| Temperatura_Mancal | REAL | 4 | 0–31 | 65°C → 92°C (aquecimento) |
| Corrente_Fase | REAL | 8 | 0–31 | ~120A ± 5 / Pico 200A |
| Disjuntor_OK | BOOL | 12 | bit 0 | True (falha: 5%/ciclo) |
| Emergencia_Ativa | BOOL | 12 | bit 1 | False (falha: 5%/ciclo) |

---

## 🚨 Lógica de Falhas do Simulador

O `simulador_servidor_clp.py` implementa eventos automáticos:

| Evento | Probabilidade | Comportamento |
|---|---|---|
| **Trip do Disjuntor** | 2.5% / ciclo | Velocidade=0, Corrente=0, Disjuntor=False, espera 5s |
| **E-Stop Ativado** | 2.5% / ciclo | Velocidade=0, Corrente=0, Emergência=True, espera 5s |
| **Superaquecimento** | Automático (Temp > 85°C) | Pico de corrente para 200A |

---

## 📊 Funcionalidades do Dashboard

| Componente | Descrição |
|---|---|
| **🔵 KPI Velocidade** | RPM com cor azul, variação em tempo real |
| **🟠 KPI Temperatura** | Colorização dinâmica (azul → amarelo → vermelho) |
| **🔵 KPI Corrente** | Alerta visual de sobrecarga (> 14A no MockPLC) |
| **🚨 Alarme Disjuntor** | Verde/Vermelho com animação de piscar |
| **🆘 Alarme E-Stop** | Vermelho com animação em caso de emergência |
| **🌡️ Alarme Temperatura** | Amarelo (alerta) / Vermelho (crítico) |
| **⚡ Alarme Sobrecarga** | Amarelo quando corrente excede limite |
| **📈 Gráfico Histórico** | Buffer circular de até 120 amostras |
| **⚙️ Sidebar** | IP, intervalo, limites de alarme configuráveis |
| **🔄 Fallback automático** | MockPLC ativado se CLP/servidor indisponível |

---

## 🏗️ Decisões de Engenharia

### `simulador_servidor_clp.py` — Por que `ctypes.c_uint8 * 14`?
O `snap7.Server.register_area()` exige um ponteiro C direto para a memória. O `ctypes` fornece um buffer de bytes com endereço fixo na heap, que o servidor snap7 acessa diretamente — sem cópia. Isso é análogo à memória compartilhada em sistemas RTOS de CLP reais.

### `plc_comm.py` — Por que `dataclass PLCData`?
Substitui dicionários frágeis por uma estrutura fortemente tipada. O `@dataclass` gera `__init__`, `__repr__` e `__eq__` automaticamente, e a tipagem explica o domínio ao leitor do código.

### `mock_plc.py` — Por que Duck Typing e não herança?
`SiemensPLC` e `MockPLC` implementam a mesma interface sem herança formal — **Protocolo Estrutural** (duck typing). O `app.py` aceita qualquer objeto com `.connect()`, `.read_data()` etc., seguindo o **Princípio de Substituição de Liskov** sem acoplamento a uma hierarquia.

### `app.py` — Por que `st.empty()` e não `st.rerun()`?
`st.rerun()` recria o DOM inteiro a cada ciclo, causando flicker. `st.empty()` mantém containers persistentes que são atualizados in-place — mesma técnica de Virtual DOM usado em React, adaptada para Streamlit.

### Gráfico — Por que Vega-Lite e não `st.line_chart`?
O Vega-Lite permite tema escuro completo (cores, grid, legend, tooltip) alinhado ao design industrial. O `st.line_chart` usa Altair com estilos fixos que não respeitam o CSS customizado do dashboard.

---

## 📡 Protocolo S7Comm — Contexto Técnico

O **S7Comm** é o protocolo proprietário Siemens que opera sobre **ISO-COTP → TCP/IP** na porta **102**. Ele permite:
- Leitura/escrita de **Data Blocks (DB)**, Merkers (M), Entradas (I) e Saídas (Q)
- **Sessão ISO**: handshake com TSAP (Transport Service Access Point) identificando rack/slot da CPU
- Codificação **big-endian IEEE 754** para tipos REAL (float de 32 bits)

A biblioteca `python-snap7` encapsula a `snap7.dll` (Windows) / `libsnap7.so` (Linux), que implementa tanto o **cliente** quanto o **servidor** S7Comm em C, expondo uma API Python completa para integração IT/OT.

---

## 👨‍💼 Competências Demonstradas

Este projeto evidencia domínio em:

- ✅ **Integração IT/OT** — comunicação bidirecional via protocolo industrial S7Comm
- ✅ **Indústria 4.0** — telemetria, SCADA, HMI modernos em Python
- ✅ **Python Industrial** — `python-snap7` (cliente e servidor), `ctypes`, protocolos de campo
- ✅ **Engenharia de Dados** — Pandas, séries temporais, buffer circular com `deque`
- ✅ **Desenvolvimento Web** — Streamlit, CSS customizado, design systems dark
- ✅ **Clean Code** — tipagem forte, dataclasses, duck typing, princípios SOLID
- ✅ **Resiliência de Sistema** — fallback automático, reconexão, tratamento de exceções
