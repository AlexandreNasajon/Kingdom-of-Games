import argparse
import requests
import time
import sys
import os
import json
import shutil
from cards import ALL_CARDS

# Check if openai is installed (optional if using HF)
try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False

# Check if gradio_client is installed
try:
    from gradio_client import Client
    GRADIO_AVAILABLE = True
except ImportError:
    GRADIO_AVAILABLE = False

# Constants
HF_API_URL = "https://router.huggingface.co/hf-inference/models/stabilityai/stable-diffusion-xl-base-1.0"
ASSETS_DIR = "assets"
CARDS_DIR = os.path.join(ASSETS_DIR, "cards")
SPRITES_DIR = os.path.join(ASSETS_DIR, "sprites")

# Global State
PROVIDERS = ["huggingface", "stablehorde", "playground"]
CURRENT_PROVIDER_INDEX = 0
API_KEY = None
CLIENTS = {}

def ensure_dirs():
    os.makedirs(CARDS_DIR, exist_ok=True)
    os.makedirs(SPRITES_DIR, exist_ok=True)

def get_api_key(provider):
    key = None
    # Check env vars first
    if provider == "openai":
        key = os.getenv("OPENAI_API_KEY")
    elif provider == "huggingface":
        key = os.getenv("HF_API_KEY")
    
    # Check .env file
    if not key and os.path.exists(".env"):
        with open(".env", "r") as f:
            for line in f:
                line = line.strip()
                if provider == "openai" and line.startswith("OPENAI_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip("'").strip('"')
                elif provider == "huggingface" and line.startswith("HF_API_KEY="):
                    key = line.split("=", 1)[1].strip().strip("'").strip('"')
    return key

def init_client(provider):
    global CLIENTS
    if provider in CLIENTS:
        return CLIENTS[provider]
    
    print(f"Initializing {provider} client...")
    
    if provider == "openai":
        if not OPENAI_AVAILABLE:
            raise ImportError("openai package not installed")
        key = get_api_key("openai")
        if not key:
            raise ValueError("OPENAI_API_KEY not found")
        CLIENTS["openai"] = OpenAI(api_key=key)
        
    elif provider == "playground":
        if not GRADIO_AVAILABLE:
            raise ImportError("gradio_client not installed")
        try:
            CLIENTS["playground"] = Client("playgroundai/playground-v2.5")
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Playground: {e}")
            
    elif provider == "huggingface":
        # HF uses requests, just check key
        key = get_api_key("huggingface")
        if not key:
            print("Warning: HF_API_KEY not found. Using anonymous/free tier might be limited.")
            CLIENTS["huggingface"] = "ANONYMOUS" # Marker
        else:
            CLIENTS["huggingface"] = key
            
    elif provider == "stablehorde":
        # Stable Horde uses requests, uses anonymous key if not provided
        CLIENTS["stablehorde"] = "0000000000"
        
    return CLIENTS.get(provider)

def switch_provider():
    global CURRENT_PROVIDER_INDEX
    CURRENT_PROVIDER_INDEX = (CURRENT_PROVIDER_INDEX + 1) % len(PROVIDERS)
    new_provider = PROVIDERS[CURRENT_PROVIDER_INDEX]
    print(f"!!! Switching to provider: {new_provider} !!!")
    return new_provider

def generate_image_hf(prompt, output_path):
    key = get_api_key("huggingface")
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    
    payload = {
        "inputs": prompt,
        "parameters": {"num_inference_steps": 25}
    }
    
    response = requests.post(HF_API_URL, headers=headers, json=payload)
    
    if response.status_code != 200:
        if response.status_code == 503 or "estimated_time" in response.text:
             # Loading model is fine, but if it fails repeatedly, we switch
             wait_time = response.json().get("estimated_time", 10)
             print(f"Model loading ({wait_time:.1f}s)...")
             time.sleep(wait_time + 2)
             response = requests.post(HF_API_URL, headers=headers, json=payload)
    
    if response.status_code != 200:
        raise Exception(f"HF Error {response.status_code}: {response.text}")
        
    with open(output_path, "wb") as f:
        f.write(response.content)

def generate_image_horde(prompt, output_path):
    url_generate = "https://stablehorde.net/api/v2/generate/async"
    apikey = "0000000000" # Anonymous
    headers = {"apikey": apikey, "Content-Type": "application/json"}
    
    payload = {
        "prompt": prompt,
        "params": {
            "cfg_scale": 7.5,
            "height": 512, 
            "width": 512,
            "steps": 25,
            "sampler_name": "k_euler",
        },
        "nsfw": False,
        "censor_nsfw": True,
        "models": ["stable_diffusion"]
    }
    
    response = requests.post(url_generate, json=payload, headers=headers)
    if response.status_code != 202:
        raise Exception(f"Horde Error {response.status_code}: {response.text}")
    
    request_id = response.json()['id']
    
    start_time = time.time()
    while True:
        time.sleep(3)
        status_url = f"https://stablehorde.net/api/v2/generate/check/{request_id}"
        status_resp = requests.get(status_url)
        status = status_resp.json()
        
        if status['done']:
            break
        
        if time.time() - start_time > 180: # 3 min timeout
            raise Exception("Horde Timeout")
            
    final_url = f"https://stablehorde.net/api/v2/generate/status/{request_id}"
    final_resp = requests.get(final_url)
    final_data = final_resp.json()
    
    if not final_data.get('generations'):
         raise Exception("No generations returned from Horde")

    img_url = final_data['generations'][0]['img']
    img_resp = requests.get(img_url)
    with open(output_path, "wb") as f:
        f.write(img_resp.content)

def generate_image_playground(prompt, output_path):
    client = init_client("playground")
    result = client.predict(
        prompt,         # prompt
        "ugly, blurry, low quality", # negative_prompt
        True,           # use_negative_prompt
        0,              # seed
        1024,           # width
        1024,           # height
        3,              # guidance_scale
        True,           # randomize_seed
        api_name="/run"
    )
    # Result is (gallery, seed)
    gallery = result[0]
    if isinstance(gallery, list) and len(gallery) > 0:
        image_path = gallery[0]['image']
        shutil.copy(image_path, output_path)
    else:
        raise Exception(f"Playground failed: {result}")

def generate_image_openai(prompt, output_path, size="1024x1024"):
    client = init_client("openai")
    response = client.images.generate(
        model="dall-e-3",
        prompt=prompt,
        size=size,
        quality="standard",
        n=1,
    )
    image_url = response.data[0].url
    img_data = requests.get(image_url).content
    with open(output_path, 'wb') as f:
        f.write(img_data)

def generate_with_fallback(prompt, output_path, initial_provider=None):
    global CURRENT_PROVIDER_INDEX
    
    # Determine start provider
    if initial_provider and initial_provider in PROVIDERS:
        start_index = PROVIDERS.index(initial_provider)
        CURRENT_PROVIDER_INDEX = start_index
    
    attempts = 0
    max_attempts = len(PROVIDERS)
    
    while attempts < max_attempts:
        provider = PROVIDERS[CURRENT_PROVIDER_INDEX]
        print(f"Generating with {provider}: {prompt[:40]}...")
        
        try:
            if provider == "huggingface":
                generate_image_hf(prompt, output_path)
            elif provider == "stablehorde":
                generate_image_horde(prompt, output_path)
            elif provider == "playground":
                generate_image_playground(prompt, output_path)
            
            print(f"Success! Saved to {output_path}")
            return True
            
        except Exception as e:
            print(f"Error with {provider}: {e}")
            switch_provider()
            attempts += 1
            time.sleep(1)
            
    print(f"All providers failed for {output_path}")
    return False

def generate_card_art(provider="huggingface"):
    print("--- Generating Card Art ---")
    count = 0
    for card in ALL_CARDS:
        safe_name = "".join(c for c in card.name if c.isalnum() or c in (' ', '_', '-')).strip()
        filename = f"{safe_name}.png"
        path = os.path.join(CARDS_DIR, filename)
        
        if os.path.exists(path):
            # print(f"Skipping {card.name} (exists)")
            continue
            
        description = card.flavor_text if card.flavor_text else f"A {card.subtype.name.lower()} unit."
        prompt = f"Fantasy art of {card.name}. {description}. Style: Digital fantasy painting, detailed, dynamic lighting, high resolution, no text, no borders, no card frame, character art only, full bleed."
        
        success = generate_with_fallback(prompt, path, initial_provider=provider)
        if success:
            count += 1
            # Rate limit politeness
            time.sleep(2)
            
    print(f"Generated {count} new images.")

def generate_sprites(provider="huggingface"):
    print("--- Generating Sprites ---")
    sprites = [
        ("player", "Pixel art top-down character sprite of a desert traveler, wearing a cloak and hood, facing forward. Game asset style, transparent background."),
        ("sand_a", "Top-down desert sand texture tile, seamless pattern, golden sand dunes. Game asset style."),
        ("sand_b", "Top-down desert sand texture tile, seamless pattern, slightly darker golden sand. Game asset style."),
        ("tent", "Pixel art top-down view of a desert nomad tent. Game asset style, transparent background."),
        ("shop", "Pixel art top-down view of a desert shop entrance or bazaar stall with wares. Game asset style, transparent background."),
        ("arena", "Pixel art top-down view of a coliseum or battle arena entrance in the desert. Game asset style, transparent background."),
        ("cactus", "Pixel art top-down view of a desert cactus. Game asset style, transparent background."),
        ("card_back", "Fantasy card back design, intricate geometric patterns, mystical, dark blue and gold color scheme.")
    ]
    
    for name, prompt in sprites:
        path = os.path.join(SPRITES_DIR, f"{name}.png")
        if os.path.exists(path): continue
        
        generate_with_fallback(prompt, path, initial_provider=provider)

def main():
    parser = argparse.ArgumentParser(description="Generate game assets using AI.")
    parser.add_argument("--key", type=str, help="Your API Key")
    parser.add_argument("--provider", type=str, choices=["openai", "huggingface", "stablehorde", "playground", "auto"], default="auto", help="AI Provider")
    parser.add_argument("--mode", type=str, choices=["cards", "sprites", "all"], default="all", help="Generation mode")
    args = parser.parse_args()
    
    ensure_dirs()
    
    start_provider = "huggingface"
    if args.provider != "auto":
        start_provider = args.provider
        # If specific provider selected, maybe we shouldn't fallback?
        # But user requested fallback logic.
        # We'll treat args.provider as "preferred start".
    
    if args.mode in ["cards", "all"]:
        generate_card_art(start_provider)
    if args.mode in ["sprites", "all"]:
        generate_sprites(start_provider)

if __name__ == "__main__":
    main()
