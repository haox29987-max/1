import os
import base64
import requests
import re
from datetime import datetime

class CloudAPI:
    # ❌ 移除了原本写死的全局 api_key
    api_base = "https://yunwu.ai"
    image_model = "doubao-seedream-4-5-251128"

    @classmethod
    def test_model(cls, text_model, api_key=None):
        """✅ 修改：接收外部传入的 api_key"""
        if not api_key:
            return {"status": "error", "message": "未提供测试用的 API Key"}
        try:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            data = {
                "model": text_model, 
                "messages": [{"role": "user", "content": "Say this is a test!"}], 
                "temperature": 0.7
            }
            response = requests.post(f"{cls.api_base}/v1/chat/completions", headers=headers, json=data, timeout=30)
            if response.status_code == 200:
                return {"status": "success", "message": response.json()['choices'][0]['message']['content']}
            return {"status": "error", "message": f"API 请求失败: {response.text}"}
        except Exception as e:
            return {"status": "error", "message": f"请求出错: {str(e)}"}

    @classmethod
    def generate_image(cls, prompt, reference_images=None, save_dir=None, api_key=None):
        if not api_key:
            print("[Error] 缺少专属 API Key")
            return None
        try:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            data = {
                "model": cls.image_model,
                "prompt": prompt,
                "size": "2K",
                "response_format": "b64_json",
                "watermark": False
            }
            if reference_images:
                image_urls = []
                for img_path in reference_images:
                    if img_path and os.path.exists(img_path):
                        with open(img_path, "rb") as f:
                            b64 = base64.b64encode(f.read()).decode('utf-8')
                        image_urls.append(f"data:image/jpeg;base64,{b64}")
                if image_urls:
                    data["image"] = image_urls[:5] 

            print(f"[Core] 调用生图... 参考图数量: {len(reference_images) if reference_images else 0}")
            response = requests.post(f"{cls.api_base}/v1/images/generations", headers=headers, json=data, timeout=120)
            
            if response.status_code == 200:
                result = response.json()
                if 'data' in result and len(result['data']) > 0:
                    b64_str = result['data'][0].get('b64_json')
                    if save_dir and b64_str:
                        if not os.path.exists(save_dir): os.makedirs(save_dir)
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        filepath = os.path.join(save_dir, f"gen_{timestamp}.jpg")
                        with open(filepath, "wb") as f:
                            f.write(base64.b64decode(b64_str))
                        return filepath
            return None
        except Exception as e:
            print(f"[Error] 生图失败: {e}")
            return None

    @classmethod
    def analyze_images_with_text(cls, image_paths, text_prompt, text_model="gpt-5.2", api_key=None):
        if not api_key:
            return "分析出错: 该账号未配置专属 API Key！请联系管理员。"
        try:
            headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
            content_parts = []
            for img_path in image_paths:
                if img_path and os.path.exists(img_path):
                    with open(img_path, "rb") as f:
                        b64 = base64.b64encode(f.read()).decode('utf-8')
                    content_parts.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
            content_parts.append({"type": "text", "text": text_prompt})
            
            data = {
                "model": text_model, 
                "messages": [{"role": "user", "content": content_parts}], 
                "temperature": 0.7,
                "max_tokens": 3000
            }
            
            response = requests.post(f"{cls.api_base}/v1/chat/completions", headers=headers, json=data, timeout=120)
            if response.status_code == 200:
                return response.json()['choices'][0]['message']['content']
            return f"API 请求失败: {response.text}"
        except Exception as e:
            return f"分析出错: {e}"

class ProductProcessor:
    @staticmethod
    def gen_3view(product_info, images, save_dir, api_key=None):
        prompt = """请参考上传的所有产品图片，综合理解产品的各个角度和细节。

1. 要完全跟原产品一致，不要出现任何一丁点不一致的情况
2. **布局结构（严格执行）：**
    * 图像必须包含三个独立的视图，呈**平行排列**
    * 前视图
    * 后视图
    * 侧视图
    * 三个视图之间保持适当、均匀的间距，且在视觉上对齐
3. 产品如果出现多个颜色，只需展示一个颜色即可，不要出现颜色整合这种情况

**负面限制（严格禁止）：**
* 禁止出现任何人物、身体部位（如手）
* 禁止出现任何不属于产品本身的额外道具或物体
* 禁止使用透视投影，必须是严格的正投影
* 禁止出现动画设计

**输出风格要求：**
- 必须是**超写实摄影风格**，不是插画，不是设计稿，不是渲染图
- 要有真实的材质感、光影过渡、物理反射
- 看起来像是用专业相机在摄影棚拍摄的产品实物
- 禁止扁平化、禁止线框、禁止卡通风格"""
        return CloudAPI.generate_image(prompt, images, save_dir, api_key=api_key)

    @staticmethod
    def gen_interaction(product_info, product_img, model_img, save_dir, custom_prompt=None, api_key=None):
        base = f"""你是由 iPhone 17 Pro Max 驱动的**计算摄影引擎**。你的目标是生成超逼真、自发感强烈的 UGC（用户生成内容）。

产品信息：{product_info.get('introduction', '未知产品')}
品牌：{product_info.get('brand', '未知品牌')}

### 2. 视觉美学：iPhone 17 Pro Max 质感
* **镜头模拟：** 24mm 主摄（f/1.7 光圈）
* **画质特征：** 48MP HEIF 美学，高锐度，宽动态范围
* **光影：** 自然、未经过度后期处理的环境光
* **皮肤渲染：** **至关重要。** 必须显示毛孔、细微瑕疵和自然油脂感，严禁AI塑料皮肤
* **景深：** 自然的计算摄影虚化

### 3. 生成指令
让参考图中的人物在自然状态下使用或穿戴该产品，合成一张竖屏（9:16）的生活快照。

**强制约束：**
* **身份一致性：** 面部特征必须与参考图完美匹配
* **产品还原度：** 物体的形状和纹理必须与参考图完美匹配
* **物理与人体工学：** 握持和穿戴必须符合物理规律
* **环境氛围：** 凌乱而精致、充满生活气息的家居背景

### 4. 输出规格
* **比例：** 9:16
* **风格：** 抓拍、自发、高保真手机摄影"""
        prompt = f"{base}\n附加场景要求：{custom_prompt}" if custom_prompt else base
        refs = [model_img, product_img] if model_img else [product_img]
        refs = [r for r in refs if r]
        return CloudAPI.generate_image(prompt, refs, save_dir, api_key=api_key)

    @staticmethod
    def gen_points(product_info, images, text_model="gpt-5.2", api_key=None):
        prompt = f"""你是一位专业的电商产品分析师。请根据提供的多张图片和产品信息，生成5个核心卖点。

【产品信息】
产品名称：{product_info.get('introduction', '未知产品')}
品牌：{product_info.get('brand', '未知')}
国家：{product_info.get('country', '未知')}
类目：{product_info.get('category', '未知')}
价格：{product_info.get('price', '未知')}

【分析要求】
1. 综合理解所有图片：
   - 产品原图：了解产品的外观、颜色、材质、细节
   - 白底三视图：了解产品的结构、尺寸、比例
   - 模特交互图：了解产品的使用场景、人体工学、效果

2. 生成5个核心卖点，每个卖点一句话：
   - 要突出产品的独特优势
   - 要结合图片中展示的实际效果
   - 要用消费者能立刻理解的表达方式
   - 要适合电商平台展示

请按以下格式输出：
1. [卖点1]
2. [卖点2]
3. [卖点3]
4. [卖点4]
5. [卖点5]

只输出卖点内容，不要其他解释文字。"""
        content = CloudAPI.analyze_images_with_text(images, prompt, text_model, api_key=api_key)
        lines = [line.strip() for line in content.split('\n') if line.strip()]
        clean_lines = [re.sub(r'^(\d+[\.、]\s*|\[卖点\d+\]\s*)+', '', line).strip() for line in lines]
        return [line for line in clean_lines if line][:5]

    @staticmethod
    def gen_script(product_info, images, points, custom_prompt=None, text_model="gpt-5.2", api_key=None):
        selling_points_text = "\n".join(points) if points else "无"
        prompt = f"""# Role
You are a professional US TikTok E-commerce Director and an expert AI Prompt Engineer.

# Product Information
Product: {product_info.get('introduction', '未知产品')}
Brand: {product_info.get('brand', '未知')}
Category: {product_info.get('category', '未知')}
Price: {product_info.get('price', '未知')}

# Selling Points:
{selling_points_text}

# Tasks:
Based on ALL the uploaded images (product photos, three-view diagram, and lifestyle interaction photos), complete:

## Task 1: Product & Scene Analysis
Analyze the product's material, color, design features from all product photos.
Analyze the character's appearance, posture, outfit, and environment from interaction photos.
Analyze the product structure from the three-view diagram.

## Task 2: AI Video Generation Prompt
Write a comprehensive **English Prompt** for AI video generation:
- Style: US UGC TikTok, authentic, lifestyle-oriented
- Specs: 9:16, 4k, Photorealistic
- Duration: 8 seconds
- Visual consistency: Must maintain character identity from interaction photos
- Product accuracy: Must maintain product appearance from all reference photos
- Camera: Fast cuts, multi-shot structure, transition from lifestyle shot to product details

## Task 3: English Script
Write an 8-second English voiceover script:
- Tone: Enthusiastic, native American English
- Use natural hooks and TikTok-appropriate slang
- Word count must fit within 8 seconds for perfect lip-sync compatibility
"""
        if custom_prompt:
            prompt += f"\nExtra Requirement: {custom_prompt}"
        return CloudAPI.analyze_images_with_text(images, prompt, text_model, api_key=api_key)