import grpc
import bcrypt
import mysql.connector
from concurrent import futures

# Impor stub yang digenerate
import auth_pb2
import auth_pb2_grpc
import items_pb2
import items_pb2_grpc

# --- Koneksi Database (Contoh) ---
# Pastikan ini sesuai dengan database Laravel Anda
db_config = {
    'user': 'root',
    'password': '',
    'host': '127.0.0.1',
    'database': 'baru' # Sesuaikan dengan nama DB Anda
}

def get_db_connection():
    conn = mysql.connector.connect(**db_config)
    return conn, conn.cursor(dictionary=True)

# --- Implementasi Servicer Auth ---
class AuthServicer(auth_pb2_grpc.AuthServiceServicer):
    
    def Register(self, request, context):
        conn, cursor = get_db_connection()
        
        # Hash password menggunakan bcrypt (kompatibel dengan Laravel)
        hashed_password = bcrypt.hashpw(request.password.encode('utf-8'), bcrypt.gensalt())
        
        try:
            query = "INSERT INTO users (name, email, password, role) VALUES (%s, %s, %s, %s)"
            # Asumsi default role 'user'
            cursor.execute(query, (request.name, request.email, hashed_password.decode('utf-8'), 'user'))
            conn.commit()
            
            user_id = cursor.lastrowid
            cursor.close()
            conn.close()
            
            user_proto = auth_pb2.User(id=user_id, name=request.name, email=request.email)
            return auth_pb2.AuthResponse(success=True, message="Registrasi berhasil", user=user_proto)
            
        except mysql.connector.Error as err:
            return auth_pb2.AuthResponse(success=False, message=f"Error: {err}")

    def Login(self, request, context):
        conn, cursor = get_db_connection()
        
        try:
            query = "SELECT * FROM users WHERE email = %s"
            cursor.execute(query, (request.email,))
            user = cursor.fetchone()
            
            if user and bcrypt.checkpw(request.password.encode('utf-8'), user['password'].encode('utf-8')):
                # Login berhasil
                user_proto = auth_pb2.User(id=user['id'], name=user['name'], email=user['email'])
                cursor.close()
                conn.close()
                # Anda bisa generate JWT di sini dan memasukkannya ke token
                return auth_pb2.AuthResponse(success=True, message="Login berhasil", user=user_proto)
            else:
                return auth_pb2.AuthResponse(success=False, message="Email atau password salah")
                
        except mysql.connector.Error as err:
            return auth_pb2.AuthResponse(success=False, message=f"Error: {err}")

# --- Implementasi Servicer Item ---
class ItemServicer(items_pb2_grpc.ItemServiceServicer):

    def CreateItem(self, request, context):
        conn, cursor = get_db_connection()
        try:
            query = "INSERT INTO items (name, quantity, condition, created_at, updated_at) VALUES (%s, %s, %s, NOW(), NOW())"
            cursor.execute(query, (request.name, request.quantity, request.condition))
            conn.commit()
            item_id = cursor.lastrowid
            
            item_proto = items_pb2.Item(id=item_id, name=request.name, quantity=request.quantity, condition=request.condition)
            return items_pb2.ItemResponse(success=True, message="Barang berhasil ditambahkan", item=item_proto)
            
        except mysql.connector.Error as err:
            return items_pb2.ItemResponse(success=False, message=f"Error: {err}")

    def GetItem(self, request, context):
        conn, cursor = get_db_connection()
        try:
            query = "SELECT * FROM items WHERE id = %s"
            cursor.execute(query, (request.id,))
            item = cursor.fetchone()
            
            if item:
                item_proto = items_pb2.Item(id=item['id'], name=item['name'], quantity=item['quantity'], condition=item['condition'])
                return items_pb2.ItemResponse(success=True, item=item_proto)
            else:
                return items_pb2.ItemResponse(success=False, message="Barang tidak ditemukan")
        
        except mysql.connector.Error as err:
            return items_pb2.ItemResponse(success=False, message=f"Error: {err}")

    # ... Implementasikan UpdateItem, DeleteItem, dan ListItems dengan pola yang sama ...
    
    def ListItems(self, request, context):
        conn, cursor = get_db_connection()
        try:
            query = "SELECT * FROM items"
            cursor.execute(query)
            items = cursor.fetchall()
            
            item_protos = []
            for item in items:
                item_protos.append(items_pb2.Item(id=item['id'], name=item['name'], quantity=item['quantity'], condition=item['condition']))
            
            return items_pb2.ListItemsResponse(success=True, items=item_protos)
        
        except mysql.connector.Error as err:
            return items_pb2.ListItemsResponse(success=False)


# --- Fungsi untuk Menjalankan Server ---
def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    
    auth_pb2_grpc.add_AuthServiceServicer_to_server(AuthServicer(), server)
    items_pb2_grpc.add_ItemServiceServicer_to_server(ItemServicer(), server)
    
    print("Memulai server gRPC di port 50051...")
    server.add_insecure_port('[::]:50051')
    server.start()
    server.wait_for_termination()

if __name__ == '__main__':
    serve()