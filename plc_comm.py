"""
plc_comm.py - Camada de Conexão OT (Operational Technology)
============================================================
Responsável pela comunicação industrial com CLPs Siemens S7-1200/1500
via protocolo S7Comm, utilizando a biblioteca python-snap7.

Mapa de Memória (DB10):
  Offset  0  -> Velocidade    (REAL / 4 bytes)  : RPM do motor
  Offset  4  -> Temperatura   (REAL / 4 bytes)  : °C do processo
  Offset  8  -> Corrente      (REAL / 4 bytes)  : Ampères do acionamento
  Offset 12  -> Disjuntor_OK  (BOOL / bit 0)   : Estado do disjuntor principal
  Offset 12  -> Emergencia_Ativa (BOOL / bit 1): Botão de emergência ativado
"""

import snap7
import snap7.util as s7_util
import logging
from dataclasses import dataclass
from typing import Optional

# ---------------------------------------------------------------------------
# Compatibilidade v1.x / v2.x do python-snap7
# Na API v2.x, Client está direto no namespace raiz: snap7.Client()
# Na API v1.x, ficava em snap7.client.Client()
# ---------------------------------------------------------------------------
try:
    _ClientClass = snap7.Client          # v2.x
except AttributeError:
    import snap7.client
    _ClientClass = snap7.client.Client  # v1.x

# Configuração básica de logging para rastreabilidade industrial
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("plc_comm")


# ---------------------------------------------------------------------------
# Dataclass de resultado - estrutura de dados da leitura do CLP
# ---------------------------------------------------------------------------
@dataclass
class PLCData:
    """Representa um snapshot dos dados lidos do CLP."""
    velocidade: float       # RPM do motor principal
    temperatura: float      # Temperatura do processo em °C
    corrente: float         # Corrente elétrica em Ampères
    disjuntor_ok: bool      # True = Disjuntor fechado (circuito OK)
    emergencia_ativa: bool  # True = Botão de emergência pressionado


# ---------------------------------------------------------------------------
# Classe principal de comunicação com o CLP Siemens
# ---------------------------------------------------------------------------
class SiemensPLC:
    """
    Gerencia a conexão e leitura de dados de um CLP Siemens S7-1200/1500
    via protocolo S7Comm (porta TCP 102).

    Attributes:
        ip (str): Endereço IP do CLP na rede industrial (rede OT).
        rack (int): Rack físico do CLP (padrão 0 para S7-1200/1500).
        slot (int): Slot da CPU no rack (1 para S7-1200, 0 para S7-1500).
    """

    # Constantes do mapa de memória do DB10
    DB_NUMBER: int = 10
    OFFSET_VELOCIDADE: int = 0
    OFFSET_TEMPERATURA: int = 4
    OFFSET_CORRENTE: int = 8
    OFFSET_FLAGS: int = 12       # Byte que contém os bits booleanos
    BIT_DISJUNTOR: int = 0       # Bit 0 do byte 12
    BIT_EMERGENCIA: int = 1      # Bit 1 do byte 12
    READ_LENGTH: int = 14        # Total de bytes a ler do DB

    def __init__(
        self,
        ip: str = "192.168.0.1",
        rack: int = 0,
        slot: int = 1,
        port: int = 102,
    ) -> None:
        self.ip = ip
        self.rack = rack
        self.slot = slot
        self.port = port
        self.last_error: Optional[Exception] = None
        self._client = _ClientClass()
        self._connected: bool = False
        logger.info(
            f"SiemensPLC instanciado -> IP={self.ip} | Rack={self.rack} | Slot={self.slot} | Port={self.port}"
        )

    def connect(self) -> bool:
        """
        Estabelece a conexão TCP com o CLP via S7Comm.

        Returns:
            bool: True se a conexão foi estabelecida com sucesso, False caso contrário.
        """
        try:
            self.last_error = None
            logger.info(f"Tentando conectar ao CLP em {self.ip}:{self.port}...")
            self._client.connect(self.ip, self.rack, self.slot, tcp_port=self.port)
            self._connected = self._client.get_connected()
            if self._connected:
                cpu_info = self._client.get_cpu_info()
                logger.info(
                    f"Conexão estabelecida! CPU: {cpu_info.ModuleTypeName.decode().strip()}"
                )
            return self._connected
        except Exception as exc:
            self.last_error = exc
            logger.error(f"Falha na conexão com o CLP: {exc}")
            self._connected = False
            return False

    def disconnect(self) -> None:
        """Encerra a conexão com o CLP de forma segura."""
        if self._connected:
            self._client.disconnect()
            self._connected = False
            logger.info("Desconectado do CLP.")

    def is_connected(self) -> bool:
        """Verifica se a conexão está ativa."""
        return self._connected and self._client.get_connected()

    def read_data(self) -> Optional[PLCData]:
        """
        Lê e decodifica os dados do Data Block DB10 do CLP.

        A leitura retorna um buffer de bytes brutos que é então
        decodificado conforme o mapa de memória definido.

        Returns:
            PLCData: Objeto com os valores decodificados, ou None em caso de erro.
        """
        if not self.is_connected():
            logger.warning("Tentativa de leitura sem conexão ativa. Tentando reconectar...")
            if not self.connect():
                return None

        try:
            # Lê READ_LENGTH bytes a partir do offset 0 do DB10
            raw_data: bytearray = self._client.db_read(
                db_number=self.DB_NUMBER,
                start=0,
                size=self.READ_LENGTH,
            )
            
            # Registra os bytes brutos lidos para diagnóstico de comunicação
            logger.info(f"Bytes brutos lidos do CLP DB10: {list(raw_data)}")

            # Decodifica os valores usando os utilitários do snap7
            velocidade: float = round(
                s7_util.get_real(raw_data, self.OFFSET_VELOCIDADE), 2
            )
            temperatura: float = round(
                s7_util.get_real(raw_data, self.OFFSET_TEMPERATURA), 2
            )
            corrente: float = round(
                s7_util.get_real(raw_data, self.OFFSET_CORRENTE), 2
            )
            disjuntor_ok: bool = s7_util.get_bool(
                raw_data, self.OFFSET_FLAGS, self.BIT_DISJUNTOR
            )
            emergencia_ativa: bool = s7_util.get_bool(
                raw_data, self.OFFSET_FLAGS, self.BIT_EMERGENCIA
            )

            logger.debug(
                f"Leitura OK | Vel={velocidade} RPM | Temp={temperatura}°C | "
                f"Cor={corrente}A | Disj={disjuntor_ok} | Emg={emergencia_ativa}"
            )

            return PLCData(
                velocidade=velocidade,
                temperatura=temperatura,
                corrente=corrente,
                disjuntor_ok=disjuntor_ok,
                emergencia_ativa=emergencia_ativa,
            )

        except Exception as exc:
            logger.error(f"Erro ao ler dados do DB{self.DB_NUMBER}: {exc}")
            self._connected = False
            return None

    def __repr__(self) -> str:
        status = "CONECTADO" if self._connected else "DESCONECTADO"
        return f"SiemensPLC(ip={self.ip!r}, rack={self.rack}, slot={self.slot}, status={status})"
