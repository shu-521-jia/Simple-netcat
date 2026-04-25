import shlex
import subprocess
import socket
import argparse
import sys
import textwrap
import threading
import time




def execute1(cmd,timeout=10):
    cmd = cmd.strip()
    if not cmd :
        return ""
    try:
        result = subprocess.check_output(shlex.split(cmd),stderr=subprocess.STDOUT,timeout=timeout,text=True)
        return result
    except subprocess.TimeoutExpired as e:
        print(f'[!]执行命令时超时: {str(e)}')
    except subprocess.CalledProcessError as e:
        print(f'[!]命令执行失败, 返回码:{e.returncode},信息: {e.output.decode()} ')
    except FileNotFoundError as e:
        print(f'[!]命令执行失败或路径错误: {str(e)}')
    except Exception as e:
        print(f'[!]执行命令时出错: {str(e)}')

class Netcat:
    # 初始化
    def __init__(self,args):
        self.args = args
        # self.buffer = buffer.encode()
        self.socket = socket.socket()
        self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1) # 方便快速重启

    # 作为客户端
    def send(self):
        try:
            print(f'[-]尝试连接到{self.args.target}:{self.args.port}...')
            self.socket.connect((self.args.target,self.args.port))
            print(f'[+]连接成功')
            time.sleep(0.5)
            buffer = input('[+]请输入指令:')
            if buffer:
                self.socket.send(buffer.encode())
        except Exception as e:
            print(f'[-]连接出错: {str(e)}')


        try:
            while True:
                # 接收
                recv_len = 1
                response = ''
                while recv_len:
                    data = self.socket.recv(4096)
                    recv_len = len(data)
                    response += data.decode()
                    if recv_len == 0:
                        break

                    if recv_len < 4096:
                        # recv_len = 0 这里不能添加置零,不能把长度小于4096作为发送完成的标志
                        break
                if recv_len == 0:
                    break

                if response:
                    print(response)

                # 发送
                buffer = input('> ')
                if buffer.strip().lower() == 'exit':
                    print(f'[!]退出...')
                    break
                buffer += '\n'
                self.socket.send(buffer.encode())
        except Exception as e:
            print(f'[!]出错: {str(e)}')
        finally:
            self.socket.close()
            sys.exit()

    # 作为服务端
    def listen(self):
        self.socket.bind((self.args.target,self.args.port))
        print(f'[+]正在监听: {self.args.port}...')
        self.socket.listen(5)

        while 1:
            client, addr = self.socket.accept()
            print(f'[+]收到来自:{addr[0]}:{addr[1]}的连接')
            thread = threading.Thread(target=self.handle,args=(client,))
            thread.start()


    def handle(self,client_socket):
        with client_socket as sock:
            # 命令执行
            if self.args.execute:
                output = execute1(self.args.execute)
                sock.send(output.encode())

            # 文件上传
            elif self.args.upload:
                with open(self.args.upload,'wb') as f:
                    file_size = 0
                    while True:
                        data = sock.recv(4096)
                        file_size += len(data)
                        if data:
                            f.write(data)
                        else:
                            break

                message = f'[+]文件上传成功.\n[+]位置: {self.args.upload},大小: {file_size}'
                sock.send(message.encode())

            # 打开cmd
            elif self.args.command:
                cmd_buffer = b''
                while True:
                    try:
                        sock.send(b'BHP#>')
                        if b'\n' not in cmd_buffer:
                            cmd_buffer += sock.recv(1024)
                        response = execute1(cmd_buffer.decode())
                        if response:
                            sock.send(response.encode())
                        cmd_buffer = b''
                    except Exception as e:
                        print(f'[!]服务端出错: {str(e)}')
                        sock.close()
                        sys.exit()
    # 入口函数
    def run(self):
        if self.args.listen:
            self.listen()
        else:
            self.send()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(
        description='Simplify netcat',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""Example
        python netcat.py  -p 5555 -l -c # command shell
        python netcat.py  -p 6666 -l -u=mytest.txt # upload to file
        python netcat.py  -p 5555 -l -e=\"cat /etc/passwd\" # execute command
        python netcat.py -t 127.0.0.1 -p 5555 # connect to server
        """)
    )

    parser.add_argument('-c','--command',action='store_true',help='command shell')
    parser.add_argument('-e','--execute',help='execute command')
    parser.add_argument('-l','--listen',action='store_true',help='listen')
    parser.add_argument('-p','--port',type=int,default=4444,help='port')
    parser.add_argument('-t','--target',default='127.0.0.1',help='target ip')
    parser.add_argument('-u', '--upload', help='upload file')

    args = parser.parse_args()



    nc = Netcat(args)
    nc.run()

