from curl_cffi import requests
import re
import os
import json

def decode_val(val_str):
    """
    处理源码中被转义的字符
    """
    try:
        return json.loads(f'"{val_str}"')
    except:
        return val_str

def get_product_info(pid):
    url = f"https://www.fastmoss.com/zh/e-commerce/detail/{pid}"
    print(f"[*] 正在扫描 PID: {pid}")
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://www.fastmoss.com/",
    }
    
    try:
        resp = requests.get(url, impersonate="chrome120", headers=headers, timeout=20)
        resp.encoding = 'utf-8'
        html = resp.text

        # 1. 提取数据块
        chunks = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\]\)', html, re.S)
        full_content = "".join(chunks)

        def search(source, key, is_list=False):
            if is_list:
                p = rf'\\"{key}\\":\[\\"(.*?)\\"\]'
                m = re.search(p, source)
                return decode_val(m.group(1)) if m else "N/A"
            else:
                p = rf'\\"{key}\\":\\"(.*?)\\"'
                m = re.search(p, source)
                return decode_val(m.group(1)) if m else "N/A"

        # 2. 字段匹配
        intro_match = re.search(r'<title>查看\[(.*?)\]', html)
        introduction = intro_match.group(1) if intro_match else search(full_content, "title")
        
        brand = "N/A"
        shop_pattern = r'\\"shop\\":\{[^}]*?\\"seller_id\\":\\"[^"]*\\"[^}]*?\\"name\\":\\"([^"\\]*)\\"'
        shop_match = re.search(shop_pattern, full_content)
        if shop_match:
            brand = decode_val(shop_match.group(1))
        else:
            shop_pattern2 = r'"shop":\{"seller_id":"[^"]*","name":"([^"]*)"'
            shop_match2 = re.search(shop_pattern2, html)
            if shop_match2:
                brand = shop_match2.group(1)

        country = search(full_content, "region_name")
        raw_price = search(full_content, "real_price")
        price = raw_price.replace('$$', '$') if raw_price != "N/A" else "N/A"
        
        cat1 = search(full_content, "category_name", is_list=True)
        cat2 = search(full_content, "category_name_l2", is_list=True)
        cat3 = search(full_content, "category_name_l3", is_list=True)
        category_full = " > ".join(filter(lambda x: x != "N/A", [cat1, cat2, cat3]))

        images = []
        img_block = re.search(r'\\"cover_list\\":\[(.*?)]', full_content)
        if img_block:
            images = [decode_val(i) for i in re.findall(r'\\"(.*?)\\"', img_block.group(1))]

        return {
            "introduction": introduction,
            "brand": brand,
            "country": country,
            "category": category_full,
            "price": price,
            "images": images
        }

    except Exception as e:
        print(f"[!] 爬虫解析错误: {e}")
        return None

# 👇 这里是你报错的地方，我已经修复了缩进和参数
def download_images(pid, images, save_dir):
    """下载图片到指定目录并返回本地绝对路径列表"""
    if not images: return []
    
    # 确保目录存在
    if not os.path.exists(save_dir): 
        os.makedirs(save_dir)
    
    saved_paths = []
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Referer": "https://www.fastmoss.com/"
    }

    print(f"[*] 正在下载 {len(images)} 张图片到 {save_dir}...")
    
    for i, img_url in enumerate(images):
        try:
            # 这里用 requests.get 可能会有 SSL 问题，如果报错可以改用 curl_cffi
            r = requests.get(img_url, headers=headers, timeout=15, impersonate="chrome120")
            
            if r.status_code == 200:
                content_type = r.headers.get('Content-Type', '').lower()
                ext = ".webp" if "webp" in content_type else ".jpg"
                
                # 文件名：prod_1.jpg
                filename = f"prod_{i+1}{ext}"
                filepath = os.path.join(save_dir, filename)
                
                with open(filepath, "wb") as f:
                    f.write(r.content)
                
                saved_paths.append(filepath)
                print(f"    - 图片 {i+1} 下载成功")
        except Exception as e:
            print(f"    - 图片 {i+1} 下载失败: {e}")
            pass
            
    return saved_paths

# 这一段是用来单独测试的，保留也没关系
if __name__ == "__main__":
    pid = input("输入PID测试: ")
    info = get_product_info(pid)
    print(info)