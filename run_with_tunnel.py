import os
import sys
import subprocess
import time
import re
import signal

def cleanup(flask_proc, ssh_proc):
    print("\nShutting down processes...")
    if ssh_proc:
        try:
            ssh_proc.terminate()
            ssh_proc.wait(timeout=2)
        except Exception:
            pass
    if flask_proc:
        try:
            flask_proc.terminate()
            flask_proc.wait(timeout=2)
        except Exception:
            pass
            
    # Clean up tunnel file
    if os.path.exists("tunnel_url.txt"):
        try:
            os.remove("tunnel_url.txt")
        except Exception:
            pass
    print("Done. Goodbye!")
    sys.exit(0)

def main():
    # Remove old tunnel url
    if os.path.exists("tunnel_url.txt"):
        try:
            os.remove("tunnel_url.txt")
        except Exception:
            pass

    print("==========================================================")
    print("           PATEL iPHONE CARE - SECURE TUNNEL              ")
    print("==========================================================")
    
    # 1. Start Flask App
    print("Starting Flask Backend Server...")
    flask_proc = subprocess.Popen(
        [sys.executable, "app.py"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    
    # Wait a bit for server to boot
    time.sleep(2.0)
    
    if flask_proc.poll() is not None:
        print("Error: Flask server failed to start. Logs:")
        out, _ = flask_proc.communicate()
        print(out)
        sys.exit(1)
        
    print("Flask Server started successfully on port 5000.")
    
    # 2. Start SSH Tunnel
    print("Establishing secure public internet tunnel (localhost.run)...")
    # Using strict host key checking disabled so it doesn't prompt the user
    ssh_cmd = ["ssh", "-o", "StrictHostKeyChecking=no", "-o", "ServerAliveInterval=60", "-R", "80:localhost:5000", "nokey@localhost.run"]
    
    ssh_proc = subprocess.Popen(
        ssh_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )

    # Watchdog to handle termination signals
    def handler(signum, frame):
        cleanup(flask_proc, ssh_proc)
        
    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)

    public_url = None
    
    # Parse SSH output line by line to extract the tunnel URL
    print("Connecting to tunnel server...")
    try:
        while True:
            # Read stdout line by line
            line = ssh_proc.stdout.readline()
            if not line:
                break
                
            # Print output to console for troubleshooting
            print(f"[Tunnel] {line.strip()}")
            
            # Check for URL format: https://xxxx.lhr.life
            # localhost.run output pattern: "xxxx.lhr.life tunneled with tls termination, https://xxxx.lhr.life"
            match = re.search(r'https://[a-zA-Z0-9.-]+\.lhr\.life', line)
            if match:
                public_url = match.group(0)
                print("\n" + "="*70)
                print(f" SUCCESS: Secure Public Link Established!")
                print(f" URL: {public_url}")
                print("="*70)
                print("\nScanning the QR Code on the welcome page will now open this URL!")
                print("Press Ctrl+C to stop both Flask and the tunnel.\n")
                
                # Write to text file
                with open("tunnel_url.txt", "w", encoding='utf-8') as f:
                    f.write(public_url)
                break
                
            # If ssh exited early
            if ssh_proc.poll() is not None:
                break
    except Exception as e:
        print(f"Error reading tunnel output: {e}")
        cleanup(flask_proc, ssh_proc)

    if not public_url:
        print("Warning: Could not extract public URL from tunnel. Falling back to local Wi-Fi IP.")
        print("Please check if your internet connection is working and SSH is allowed.")

    # 3. Keep running and forward Flask output
    try:
        while True:
            # Check if processes are alive
            if flask_proc.poll() is not None:
                print("Flask backend crashed.")
                break
            if ssh_proc.poll() is not None:
                print("SSH tunnel disconnected.")
                break
                
            # Forward Flask logs to console
            flask_line = flask_proc.stdout.readline()
            if flask_line:
                print(f"[Flask] {flask_line.strip()}")
            else:
                time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        cleanup(flask_proc, ssh_proc)

if __name__ == "__main__":
    main()
