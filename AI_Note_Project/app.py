from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import sys
import oss2  # 导入OSS SDK
import base64
from datetime import datetime
from typing import List

# 导入官方OCR SDK
from alibabacloud_ocr_api20210707.client import Client as ocr_api20210707Client
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_ocr_api20210707 import models as ocr_api_20210707_models
from alibabacloud_tea_util import models as util_models

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})

# 配置上传文件夹
UPLOAD_FOLDER = 'uploads'
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# 允许的图片格式
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# --------------------------
# OSS配置（请替换为你的信息）
# --------------------------
# 从环境变量读取OSS密钥（与OCR可共用同一套AccessKey）
OSS_ACCESS_KEY_ID = os.environ.get('ALIBABA_CLOUD_ACCESS_KEY_ID')
OSS_ACCESS_KEY_SECRET = os.environ.get('ALIBABA_CLOUD_ACCESS_KEY_SECRET')
OSS_ENDPOINT = "oss-cn-hangzhou.aliyuncs.com"  # 你的OSS Endpoint
OSS_BUCKET_NAME = "cjbpq-ocr-bucket"  # 你的Bucket名称

# 初始化OSS客户端
oss_auth = oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)
oss_bucket = oss2.Bucket(oss_auth, OSS_ENDPOINT, OSS_BUCKET_NAME)

# --------------------------
# OCR相关配置和函数
# --------------------------
# 阿里云OCR客户端初始化
def create_ocr_client() -> ocr_api20210707Client:
    config = open_api_models.Config(
        access_key_id=os.environ.get('ALIBABA_CLOUD_ACCESS_KEY_ID'),
        access_key_secret=os.environ.get('ALIBABA_CLOUD_ACCESS_KEY_SECRET')
    )
    config.endpoint = 'ocr-api.cn-hangzhou.aliyuncs.com'  # 与OSS同地域
    return ocr_api20210707Client(config)

# 上传图片到OSS并返回公网URL
def upload_to_oss(local_file_path):
    try:
        # 生成唯一的OSS文件名（避免重复）
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        original_filename = os.path.basename(local_file_path)
        oss_filename = f"ocr_images/{timestamp}_{original_filename}"  # OSS存储路径
        
        # 上传本地文件到OSS
        oss_bucket.put_object_from_file(oss_filename, local_file_path)
        
        # 生成公网可访问的URL
        return f"https://{OSS_BUCKET_NAME}.{OSS_ENDPOINT}/{oss_filename}"
    except Exception as e:
        return f"OSS上传失败：{str(e)}"

# 调用阿里云OCR识别（使用OSS URL）
def recognize_with_aliyun_ocr(image_path):
    try:
        oss_url = upload_to_oss(image_path)
        if "失败" in oss_url:
            return oss_url
        
        client = create_ocr_client()
        request = ocr_api_20210707_models.RecognizeAllTextRequest(
            url=oss_url,
            type="General"
        )
        runtime = util_models.RuntimeOptions(connect_timeout=5000, read_timeout=10000)
        resp = client.recognize_all_text_with_options(request, runtime)
        
        # 核心：将响应体转换为字典（SDK 通常支持 .to_map() 方法）
        try:
            resp_dict = resp.body.to_map()
            print(f"[响应字典] 完整数据：{resp_dict}")
        except Exception as e:
            # 如果 .to_map() 不存在，尝试暴力转换为字典（针对部分旧 SDK）
            import json
            resp_dict = json.loads(str(resp.body))
            print(f"[暴力转换] 完整数据：{resp_dict}")
        
        ocr_text = ""
        try:
            # 从字典中提取文字（兼容大小写，先试大写，再试小写）
            # 提取 data/Data 层级
            data = resp_dict.get('Data') or resp_dict.get('data')
            if not data:
                print("[提取异常] 未找到 Data 或 data 字段")
                return ""
            
            # 提取 Content/content 层级
            ocr_text = data.get('Content') or data.get('content')
            if not ocr_text:
                print("[提取异常] 未找到 Content 或 content 字段")
                # 备用：尝试从 SubImages 中拼接文字（如果 Content 为空）
                sub_images = data.get('SubImages') or []
                ocr_text_list = []
                for sub_image in sub_images:
                    block_info = sub_image.get('BlockInfo', {})
                    block_details = block_info.get('BlockDetails', [])
                    for block in block_details:
                        ocr_text_list.append(block.get('BlockContent', ''))
                ocr_text = "\n".join(ocr_text_list)
        
        except Exception as e:
            print(f"[提取异常] 错误：{str(e)}")
        
        print(f"[OCR完成] 识别结果：{ocr_text}")
        return ocr_text
    except Exception as e:
        import traceback
        print(f"[OCR异常] {traceback.format_exc()}")
        return f"识别失败：{str(e)}"

# --------------------------
# 接口路由
# --------------------------
@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'code': 400, 'message': '请上传图片文件'})
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'code': 400, 'message': '请选择要上传的图片'})
    
    if file and allowed_file(file.filename):
        # 保存文件到本地临时目录
        current_time = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = f"{current_time}_{file.filename}"
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)
        
        # 调用OCR识别（自动上传到OSS）
        ocr_result = recognize_with_aliyun_ocr(file_path)
        
        # 可选：删除本地临时文件（节省空间）
        # os.remove(file_path)
        
        return jsonify({
            'code': 200,
            'message': '图片上传并识别成功',
            'data': {
                'filename': filename,
                'ocr_text': ocr_result,
                'oss_url': f"https://{OSS_BUCKET_NAME}.{OSS_ENDPOINT}/ocr_images/{filename}"  # OSS路径
            }
        })
    else:
        return jsonify({'code': 400, 'message': '只允许上传PNG/JPG/JPEG格式的图片'})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
