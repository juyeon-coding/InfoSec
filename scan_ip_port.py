Python
# 통신이 되는 환경에서 ACL주소를 잃어버렸을 때 접속이 허용되는 ip,port 찾을려고 만든 코드
import socket
import subprocess
import concurrent.futures

TARGET = "192.168.0.1"
PORTS = [22, 443]
IFACE = "ens160"                  

def check(ip):
    for port in PORTS:
        # 1. IPv4 TCP 소켓 생성
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        # 2. 응답 대기 시간 0.15초 제한 (ACL 드롭 시 무한 대기 방지)
        s.settimeout(0.15)
        try:
            # 3. 출발지 IP를 테스트할 가상 IP로 강제 고정 (포트 0은 OS가 임시 포트 자동 할당)
            s.bind((ip, 0))
            # 4. 대상 장비의 포트로 TCP 3-Way Handshake 시도 (성공 시 0 반환)
            if s.connect_ex((TARGET, port)) == 0:
                print(f"\n[성공] ACL 허용 IP 발견: {ip} (열린 포트: {port})")
                return ip
        except Exception:
            pass
        finally:
            # 5. 사용한 소켓 자원 반납 (FIN 패킷 전송)
            s.close()
    return None

# 세 번째 옥텟(0 ~ 255) 단위로 서브넷 순회
for third in range(0, 256):
    if third in (122, 255):
        continue
    print(f"\r10.77.{third}.x 스캔 중...", end="", flush=True)
    ips = [f"10.77.{third}.{j}" for j in range(1, 255)]
    
    # 6. 서브넷 내 254개 IP를 인터페이스에 일괄 추가 (ip -batch로 속도 최적화)
    add_cmds = "\n".join(f"addr add {ip}/16 dev {IFACE}" for ip in ips)
    subprocess.run(["sudo", "ip", "-batch", "-"], input=add_cmds.encode(), stderr=subprocess.DEVNULL)
    
    # 7. 스레드 80개를 동시에 띄워 254개 IP 병렬 스캔
    found = None
    with concurrent.futures.ThreadPoolExecutor(max_workers=80) as ex:
        for res in ex.map(check, ips):
            if res:
                found = res
                break
                
    # 8. 스캔이 끝난 서브넷 IP 일괄 삭제 (인터페이스 정리)
    del_cmds = "\n".join(f"addr del {ip}/16 dev {IFACE}" for ip in ips)
    subprocess.run(["sudo", "ip", "-batch", "-"], input=del_cmds.encode(), stderr=subprocess.DEVNULL)
    
    # 9. 허용 IP를 찾으면 전체 루프 즉시 종료
    if found:
        break

print("\n10.77.0.0/16 전체 스캔 종료.")