from pathlib import Path
import socket
import device
def console(command):
 device.verify_endpoint() # same validated endpoint as adb: default 5620, or an isolated console proven to belong to this run's emulator
 s=socket.create_connection(('127.0.0.1',device.CONSOLE_PORT),timeout=3)
 def rd():
  s.settimeout(2);b=b''
  try:
   while True:
    x=s.recv(65536)
    if not x:break
    b+=x
    if b.rstrip().endswith(b'OK') or b'KO' in b:break
  except socket.timeout:pass
  return b
 rd();s.sendall(('auth '+(Path.home()/'.emulator_console_auth_token').read_text().strip()+'\r\n').encode());assert b'OK' in rd();s.sendall((command+'\r\n').encode());r=rd();s.sendall(b'quit\r\n');s.close();return r.decode(errors='replace')
