import os
import argparse
import secrets

def main():
    parser = argparse.ArgumentParser(description="Generate AES-256 encryption key")
    parser.add_argument("--output", type=str, default="keys/master.key", help="Path to save key")
    args = parser.parse_args()
    
    # 256 bits = 32 bytes
    key = secrets.token_bytes(32)
    os.makedirs(os.path.dirname(args.output), exist_ok=True)
    
    with open(args.output, "wb") as f:
        f.write(key)
        
    print(f"Generated 32-byte AES key successfully at {args.output}")
    print("\nOr, use the following hex string as an environment variable (e.g. FACE_REC_KEY):")
    print(key.hex())

if __name__ == "__main__":
    main()
