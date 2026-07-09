import inspect
import snap7

try:
    # Print the source of Server.register_area
    server_class = snap7.Server
    source_code = inspect.getsource(server_class.register_area)
    with open("f:\\Projetos\\telemetria-clp-dashboard\\scratch\\inspect_snap7.txt", "w") as f:
        f.write("=== register_area ===\n")
        f.write(source_code)
        f.write("\n=== Server class methods ===\n")
        f.write("\n".join(dir(server_class)))
except Exception as e:
    with open("f:\\Projetos\\telemetria-clp-dashboard\\scratch\\inspect_snap7.txt", "w") as f:
        f.write(f"Error: {e}")
