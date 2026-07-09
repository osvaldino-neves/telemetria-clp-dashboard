"""
mock_plc.py - Camada de Fallback / Simulador de CLP
====================================================
Simula o comportamento de um CLP Siemens S7-1200/1500 para ambientes
onde não há hardware físico disponível (demonstrações, portfólio, testes).

A classe MockPLC possui a MESMA interface pública (métodos) da classe
SiemensPLC, garantindo intercambialidade via Duck Typing em Python.

Comportamento simulado:
  - Velocidade: Onda senoidal com ruído gaussiano (simula aceleração/desaceleração)
  - Temperatura: Subida gradual com oscilações randômicas (simula aquecimento do motor)
  - Corrente:   Proporcional à velocidade com variações (simula carga elétrica real)
  - Disjuntor:  Normalmente OK (True), falha aleatória com probabilidade de 2%
  - Emergência: Normalmente inativa (False), dispara com probabilidade de 1%
"""

import math
import random
import time
import logging
from dataclasses import dataclass
from typing import Optional

# Reutiliza o dataclass definido em plc_comm para consistência de interface
from plc_comm import PLCData

logger = logging.getLogger("mock_plc")


class MockPLC:
    """
    Simulador de CLP Siemens com interface idêntica à classe SiemensPLC.

    Gera dados realistas usando funções trigonométricas e ruído aleatório
    para simular o comportamento de um processo industrial em execução.

    Attributes:
        ip (str): IP simulado (apenas para exibição de log, não conecta).
        rack (int): Rack simulado.
        slot (int): Slot simulado.
    """

    # Parâmetros do processo simulado
    VEL_NOMINAL: float = 1450.0    # RPM nominal do motor (4 polos, 60Hz)
    VEL_AMPLITUDE: float = 80.0    # Amplitude de oscilação da velocidade (RPM)
    TEMP_BASE: float = 25.0        # Temperatura ambiente base (°C)
    TEMP_AQUECIMENTO: float = 45.0 # Delta de aquecimento máximo (°C)
    COR_NOMINAL: float = 12.5      # Corrente nominal do motor (A)
    COR_VARIACAO: float = 2.0      # Faixa de variação de corrente (A)

    # Probabilidade de eventos de falha (por ciclo de leitura)
    PROB_FALHA_DISJUNTOR: float = 0.02  # 2% de chance de falha
    PROB_EMERGENCIA: float = 0.01       # 1% de chance de emergência

    def __init__(
        self,
        ip: str = "127.0.0.1",
        rack: int = 0,
        slot: int = 1,
    ) -> None:
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self._connected: bool = False
        self._start_time: float = 0.0
        self._leitura_count: int = 0

        # Estado interno de temperatura (persistido entre leituras para simular inércia térmica)
        self._temperatura_atual: float = self.TEMP_BASE

        logger.info(
            f"MockPLC instanciado (MODO SIMULAÇÃO) -> IP={self.ip} | "
            f"Rack={self.rack} | Slot={self.slot}"
        )

    def connect(self) -> bool:
        """
        Simula o estabelecimento de conexão com o CLP.
        Sempre retorna True (simulação nunca falha na conexão).

        Returns:
            bool: Sempre True.
        """
        self._connected = True
        self._start_time = time.time()
        logger.info(
            "MockPLC: Conexão simulada estabelecida com sucesso. "
            "Iniciando geração de dados artificiais."
        )
        return True

    def disconnect(self) -> None:
        """Simula a desconexão do CLP."""
        self._connected = False
        logger.info("MockPLC: Desconexão simulada.")

    def is_connected(self) -> bool:
        """Verifica se a simulação está 'conectada'."""
        return self._connected

    def read_data(self) -> Optional[PLCData]:
        """
        Gera e retorna um snapshot de dados simulados realistas do processo.

        A simulação usa:
        - Função senoidal para velocidade (simula variações de carga)
        - Subida exponencial para temperatura (simula aquecimento do motor)
        - Proporcionalidade com ruído para corrente elétrica
        - Eventos aleatórios para falhas de disjuntor e emergência

        Returns:
            PLCData: Objeto com dados simulados, ou None se não conectado.
        """
        if not self._connected:
            logger.warning("MockPLC: Tentativa de leitura sem conexão. Conectando...")
            self.connect()

        self._leitura_count += 1
        t: float = time.time() - self._start_time  # Tempo decorrido desde a conexão (s)

        # --- Velocidade (RPM) ---
        # Oscilação senoidal com período de ~30s + ruído gaussiano
        oscilacao_vel = self.VEL_AMPLITUDE * math.sin(2 * math.pi * t / 30.0)
        ruido_vel = random.gauss(0, 5.0)  # Ruído de ±5 RPM (desvio padrão)
        velocidade: float = round(
            max(0.0, self.VEL_NOMINAL + oscilacao_vel + ruido_vel), 1
        )

        # --- Temperatura (°C) ---
        # Aquecimento exponencial com saturação (simula inércia térmica) + ruído
        # A temperatura "persiste" entre leituras para simular realismo físico
        tau: float = 120.0  # Constante de tempo térmica (segundos)
        temp_estado_estacionario = self.TEMP_BASE + self.TEMP_AQUECIMENTO * (1 - math.exp(-t / tau))
        ruido_temp = random.gauss(0, 0.3)  # Ruído de ±0.3°C
        self._temperatura_atual = round(temp_estado_estacionario + ruido_temp, 1)
        temperatura: float = self._temperatura_atual

        # --- Corrente (A) ---
        # Proporcional à velocidade normalizada + variação aleatória
        fator_carga = velocidade / self.VEL_NOMINAL
        ruido_cor = random.uniform(-self.COR_VARIACAO / 2, self.COR_VARIACAO / 2)
        corrente: float = round(
            max(0.5, self.COR_NOMINAL * fator_carga + ruido_cor), 2
        )

        # --- Disjuntor OK (Bool) ---
        # Normalmente True (disjuntor fechado = circuito OK)
        # Falha aleatória com PROB_FALHA_DISJUNTOR de probabilidade
        disjuntor_ok: bool = random.random() > self.PROB_FALHA_DISJUNTOR

        # --- Emergência Ativa (Bool) ---
        # Normalmente False. Dispara aleatoriamente com PROB_EMERGENCIA
        emergencia_ativa: bool = random.random() < self.PROB_EMERGENCIA

        logger.debug(
            f"MockPLC [{self._leitura_count}] | "
            f"Vel={velocidade} RPM | Temp={temperatura}°C | "
            f"Cor={corrente}A | Disj={disjuntor_ok} | Emg={emergencia_ativa}"
        )

        return PLCData(
            velocidade=velocidade,
            temperatura=temperatura,
            corrente=corrente,
            disjuntor_ok=disjuntor_ok,
            emergencia_ativa=emergencia_ativa,
        )

    def __repr__(self) -> str:
        status = "SIMULANDO" if self._connected else "INATIVO"
        return f"MockPLC(ip={self.ip!r}, rack={self.rack}, slot={self.slot}, status={status})"
