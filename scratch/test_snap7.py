import ctypes
import time
import snap7
import snap7.util

def test_s7_server_client():
    # 1. Setup Server
    server = snap7.Server()
    
    # Try SrvArea DB
    try:
        area = snap7.SrvArea.DB
    except AttributeError:
        area = 0x84 # srvAreaDB
        
    db_number = 10
    db_size = 14
    
    MemType = ctypes.c_uint8 * db_size
    mem_buffer = MemType(*([0] * db_size))
    
    # Register the memory area
    server.register_area(area, db_number, mem_buffer)
    server.start()
    
    print("Server started on port 102 (or default).")
    
    # 2. Write initial values to ctypes array
    buf = bytearray(mem_buffer)
    snap7.util.set_real(buf, 0, 1500.0) # Vel
    snap7.util.set_real(buf, 4, 65.0)   # Temp
    snap7.util.set_real(buf, 8, 12.5)   # Cor
    snap7.util.set_bool(buf, 12, 0, True) # Disjuntor OK
    snap7.util.set_bool(buf, 12, 1, False) # Emergência
    
    for i, b in enumerate(buf):
        mem_buffer[i] = b
        
    print(f"Server mem_buffer set: {list(mem_buffer)}")
    
    # 3. Setup Client and connect to 127.0.0.1
    client = snap7.Client()
    try:
        client.connect("127.0.0.1", 0, 1)
        print(f"Client connected: {client.get_connected()}")
        
        # Read from DB10
        data = client.db_read(db_number, 0, db_size)
        print(f"Client read raw: {list(data)}")
        
        vel = snap7.util.get_real(data, 0)
        temp = snap7.util.get_real(data, 4)
        cor = snap7.util.get_real(data, 8)
        disj = snap7.util.get_bool(data, 12, 0)
        emg = snap7.util.get_bool(data, 12, 1)
        
        print(f"Decoded: Vel={vel}, Temp={temp}, Cor={cor}, Disj={disj}, Emg={emg}")
        
    except Exception as e:
        print(f"Error: {e}")
    finally:
        client.disconnect()
        server.stop()
        server.destroy()

if __name__ == "__main__":
    test_s7_server_client()
