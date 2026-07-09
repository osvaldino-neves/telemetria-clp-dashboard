import subprocess
import re
import sys
import os

def run_diagnostics():
    output_path = "f:\\Projetos\\telemetria-clp-dashboard\\scratch\\diagnostico_portas.txt"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("=== DIAGNÓSTICO DE REDE E PORTAS ===\n\n")
        
        # 1. Executa netstat -ano para ver portas 102 e 1102
        f.write("--- Portas Ativas (filtrando por 102 e 1102) ---\n")
        try:
            res = subprocess.run(["netstat", "-ano"], capture_output=True, text=True, check=True)
            lines = res.stdout.splitlines()
            found = False
            for line in lines:
                if "102" in line or "1102" in line or "8501" in line or "8502" in line:
                    f.write(line + "\n")
                    found = True
            if not found:
                f.write("Nenhuma porta S7Comm (102/1102) ou Streamlit (8501/8502) ativa no momento.\n")
        except Exception as e:
            f.write(f"Erro ao rodar netstat: {e}\n")
            
        f.write("\n")
        
        # 2. Executa tasklist para listar processos Python ativos
        f.write("--- Processos Python Rodando ---\n")
        try:
            res_tasks = subprocess.run(["tasklist", "/FI", "IMAGENAME eq python.exe"], capture_output=True, text=True, check=True)
            f.write(res_tasks.stdout + "\n")
        except Exception as e:
            f.write(f"Erro ao listar processos tasklist: {e}\n")
            
        f.write("\n")
        f.write("Fim do diagnóstico.\n")

if __name__ == "__main__":
    run_diagnostics()
