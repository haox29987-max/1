import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import os
import csv
import json
import base64
import shutil
import re
from datetime import datetime

import fastmoss_crawler
import fastmoss_core

app = FastAPI()

# ================= 配置区域 =================
BACKEND_URL = "http://cf.com:8000"

DATA_ROOT = r"D:\FastMoss_Data"
IMAGES_ROOT = os.path.join(DATA_ROOT, "images")
LOGS_DIR = os.path.join(DATA_ROOT, "logs")  
USERS_DIR = os.path.join(DATA_ROOT, "users") 
SYS_CONFIG_FILE = os.path.join(DATA_ROOT, "sys_config.json") 

os.makedirs(IMAGES_ROOT, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(USERS_DIR, exist_ok=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/images", StaticFiles(directory=IMAGES_ROOT), name="images")

# ================= 辅助函数 =================
def load_sys_config():
    if os.path.exists(SYS_CONFIG_FILE):
        try:
            with open(SYS_CONFIG_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except: pass
    return {"text_model": "gpt-5.2"}

def save_sys_config(cfg):
    with open(SYS_CONFIG_FILE, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

def log_usage(username: str, action: str, details: str):
    safe_name = re.sub(r'[\\/*?:"<>|]', "", username) if username else "unknown"
    filename = "admin_log.csv" if safe_name in ["管理员", "admin", "秦涛"] else f"{safe_name}_log.csv"
    log_file = os.path.join(LOGS_DIR, filename)
    file_exists = os.path.exists(log_file)
    try:
        with open(log_file, 'a', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(["精确时间", "操作账号", "操作动作", "详情"])
            exact_time = f"\t{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            writer.writerow([exact_time, username, action, details])
    except Exception: pass

def get_product_dir(pid, username):
    safe_name = re.sub(r'[\\/*?:"<>|]', "", username) if username else "unknown"
    d = os.path.join(IMAGES_ROOT, safe_name, pid)
    os.makedirs(d, exist_ok=True)
    return d

def to_url(local_path):
    if not local_path: return None
    try:
        rel_path = os.path.relpath(local_path, IMAGES_ROOT)
        return f"/images/{rel_path.replace(os.sep, '/')}"
    except ValueError: return None

def url_to_local(url):
    if not url: return None
    if "/images/" in url:
        rel_path = url.split("/images/")[-1]
        return os.path.join(IMAGES_ROOT, rel_path.replace("/", os.sep))
    return None

def get_user_file_path(username):
    safe_name = re.sub(r'[\\/*?:"<>|]', "", username)
    return os.path.join(USERS_DIR, f"{safe_name}.json")

def load_user(username):
    fpath = get_user_file_path(username)
    if os.path.exists(fpath):
        with open(fpath, 'r', encoding='utf-8') as f:
            return json.load(f)
    return None

def save_user(username, data):
    fpath = get_user_file_path(username)
    with open(fpath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def get_all_users():
    users = {}
    for fname in os.listdir(USERS_DIR):
        if fname.endswith('.json'):
            username = fname[:-5]
            with open(os.path.join(USERS_DIR, fname), 'r', encoding='utf-8') as f:
                users[username] = json.load(f)
    return users

# ✅ 新增：根据用户账号动态提取其专属 API Key
def get_user_api_key(username: str):
    user_data = load_user(username)
    if not user_data or not user_data.get("api_key"):
        raise HTTPException(status_code=400, detail=f"账号【{username}】未配置专属 API Key，请联系管理员在后台重新为您添加！")
    return user_data.get("api_key").strip()

# ================= 接口定义 =================
class ConfigRequest(BaseModel):
    admin_pass: str
    text_model: str

class TestModelRequest(BaseModel):
    admin_pass: str
    text_model: str

class LoginRequest(BaseModel):
    username: str
    password: str

class AdminUserRequest(BaseModel):
    admin_pass: str
    new_username: str
    new_password: str
    api_key: str  # ✅ 必传字段：分配给该用户的专属 Key

class AdminPassRequest(BaseModel):
    admin_pass: str

class AdminDeleteUserRequest(BaseModel):
    admin_pass: str
    username: str

class PidRequest(BaseModel):
    pid: str
    username: str = "unknown" 

class GenRequest(BaseModel):
    pid: str
    username: str = "unknown" 
    product: dict
    images: List[str] 
    custom_prompt: Optional[str] = None
    points: Optional[List[str]] = None
    model_image_b64: Optional[str] = None
    generated_assets: Optional[List[str]] = None

class DeleteRequest(BaseModel):
    pid: str
    username: str = "unknown"

class DeleteImageRequest(BaseModel):
    url: str
    username: str = "unknown"

class SyncHistoryRequest(BaseModel):
    username: str
    history: list

# ================= 路由 =================
@app.post("/api/admin/get-config")
def admin_get_config(req: AdminPassRequest):
    if req.admin_pass != "qt20030802": raise HTTPException(status_code=403, detail="无权操作")
    return load_sys_config()

@app.post("/api/admin/set-config")
def admin_set_config(req: ConfigRequest):
    if req.admin_pass != "qt20030802": raise HTTPException(status_code=403, detail="无权操作")
    save_sys_config({"text_model": req.text_model})
    log_usage("管理员", "全局配置", f"切换全局文字模型至：{req.text_model}")
    return {"status": "success", "config": load_sys_config()}

@app.post("/api/admin/test-model")
def admin_test_model(req: TestModelRequest):
    if req.admin_pass != "qt20030802": raise HTTPException(status_code=403, detail="无权操作")
    
    # 管理员测连通性时，如果没有全局Key了，我们随机借用系统内任意一个有Key的用户进行测试
    test_key = None
    for u in get_all_users().values():
        if u.get("api_key"):
            test_key = u["api_key"]
            break
            
    if not test_key:
        raise HTTPException(status_code=400, detail="系统内没有任何账号绑定了 API Key，无法进行测试。请先去添加一个人员！")

    res = fastmoss_core.CloudAPI.test_model(req.text_model, api_key=test_key)
    if res["status"] == "success":
        return res
    raise HTTPException(status_code=500, detail=res["message"])

@app.post("/api/admin/add-user")
def admin_add_user(req: AdminUserRequest):
    if req.admin_pass != "qt20030802": raise HTTPException(status_code=403, detail="密码错误")
    if load_user(req.new_username): raise HTTPException(status_code=400, detail="该账号已存在")
    
    # ✅ 保存进对应用户的本地 JSON 中
    save_user(req.new_username, {
        "password": req.new_password, 
        "api_key": req.api_key.strip(), 
        "history": []
    })
    log_usage("管理员", "系统管理", f"添加账号：{req.new_username} 附带 Key")
    return {"status": "success"}

@app.post("/api/admin/users")
def get_admin_users(req: AdminPassRequest):
    if req.admin_pass != "qt20030802": raise HTTPException(status_code=403, detail="无权操作")
    users = get_all_users()
    # ✅ 返回列表包含 api_key，方便前端后台页面直观地查看谁用的什么 Key
    return {"users": [{"username": k, "password": v.get("password", ""), "api_key": v.get("api_key", "未绑定")} for k, v in users.items()]}

@app.post("/api/admin/delete-user")
def admin_delete_user(req: AdminDeleteUserRequest):
    if req.admin_pass != "qt20030802": raise HTTPException(status_code=403, detail="密码错误")
    fpath = get_user_file_path(req.username)
    if os.path.exists(fpath):
        os.remove(fpath) # 物理删除专属数据库文件
        log_usage("管理员", "系统管理", f"删除用户：{req.username}")
        return {"status": "success"}
    raise HTTPException(status_code=404, detail="不存在此用户")

@app.post("/api/login")
def login(req: LoginRequest):
    user_data = load_user(req.username)
    if not user_data or user_data.get("password") != req.password:
        log_usage(req.username, "拦截", "密码错误")
        raise HTTPException(status_code=401, detail="账号不存在或密码错误！")
    log_usage(req.username, "登录", "成功")
    return {"status": "success", "user": {"username": req.username, "history": user_data.get("history", [])}}

@app.post("/api/delete")
def delete_product(req: DeleteRequest):
    dir_path = get_product_dir(req.pid, req.username)
    if os.path.exists(dir_path): shutil.rmtree(dir_path)
    log_usage(req.username, "清理资产", f"粉碎 PID:{req.pid}")
    return {"status": "deleted"}

@app.post("/api/delete-image")
def delete_image(req: DeleteImageRequest):
    local_path = url_to_local(req.url)
    if local_path and os.path.exists(local_path):
        try:
            os.remove(local_path)
            log_usage(req.username, "淘汰素材", "物理删除图片")
            return {"status": "success"}
        except Exception: pass
    return {"status": "not_found"}

@app.post("/api/analyze")
def analyze(req: PidRequest):
    info = fastmoss_crawler.get_product_info(req.pid)
    if not info: raise HTTPException(status_code=500, detail="采集失败")
    save_dir = get_product_dir(req.pid, req.username)
    local_imgs = fastmoss_crawler.download_images(req.pid, info['images'], save_dir)
    info['images'] = [to_url(p) for p in local_imgs if p]
    info['pid'] = req.pid
    log_usage(req.username, "采集", f"成功 PID:{req.pid}")
    return info

@app.post("/api/gen-3view")
def gen_3view(req: GenRequest):
    api_key = get_user_api_key(req.username) # ✅ 获取专属 API Key
    save_dir = get_product_dir(req.pid, req.username)
    local_imgs = [url_to_local(url) for url in req.images if url]
    path = fastmoss_core.ProductProcessor.gen_3view(req.product, local_imgs, save_dir, api_key=api_key)
    if path: return {"result": to_url(path)}
    raise HTTPException(status_code=500, detail="生成三视图失败")

@app.post("/api/gen-interaction")
def gen_interaction(req: GenRequest):
    api_key = get_user_api_key(req.username) # ✅ 获取专属 API Key
    save_dir = get_product_dir(req.pid, req.username)
    if not req.images: raise HTTPException(status_code=400, detail="无原图")
    product_img = url_to_local(req.images[0])
    model_img_path = None
    if req.model_image_b64:
        try:
            encoded = req.model_image_b64.split(",", 1)[1] if "," in req.model_image_b64 else req.model_image_b64
            model_img_path = os.path.join(save_dir, "custom_model_upload.jpg")
            with open(model_img_path, "wb") as f: f.write(base64.b64decode(encoded))
        except Exception: pass
    path = fastmoss_core.ProductProcessor.gen_interaction(req.product, product_img, model_img_path, save_dir, req.custom_prompt, api_key=api_key)
    if path: return {"result": to_url(path)}
    raise HTTPException(status_code=500, detail="生成失败")

@app.post("/api/gen-points")
def gen_points(req: GenRequest):
    api_key = get_user_api_key(req.username) # ✅ 获取专属 API Key
    local_imgs = [url_to_local(url) for url in req.images if url]
    cfg = load_sys_config()
    points = fastmoss_core.ProductProcessor.gen_points(req.product, local_imgs, text_model=cfg.get("text_model", "gpt-5.2"), api_key=api_key)
    return {"result": points}

@app.post("/api/gen-script")
def gen_script(req: GenRequest):
    api_key = get_user_api_key(req.username) # ✅ 获取专属 API Key
    local_imgs = [url_to_local(url) for url in req.images if url]
    if req.generated_assets:
        for asset in req.generated_assets:
            local_asset = url_to_local(asset)
            if local_asset and os.path.exists(local_asset): local_imgs.append(local_asset)
    cfg = load_sys_config()
    script = fastmoss_core.ProductProcessor.gen_script(req.product, local_imgs, req.points, custom_prompt=req.custom_prompt, text_model=cfg.get("text_model", "gpt-5.2"), api_key=api_key)
    return {"result": script}

@app.post("/api/sync-history")
def sync_history(req: SyncHistoryRequest):
    user_data = load_user(req.username)
    if not user_data: 
        user_data = {"password": "", "api_key": "", "history": []}
    user_data['history'] = req.history
    save_user(req.username, user_data)
    return {"status": "synced"}

if __name__ == "__main__":
    print(f"🚀 服务器启动！数据存储在: {DATA_ROOT}")
    uvicorn.run(app, host="0.0.0.0", port=8000)