import os
from alibabacloud_ocr_api20210707.client import Client as ocr_api20210707Client
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_ocr_api20210707 import models as ocr_api_20210707_models
from alibabacloud_tea_util import models as util_models

# 配置（与项目中一致）
ACCESS_KEY_ID = os.environ.get('ALIBABA_CLOUD_ACCESS_KEY_ID')
ACCESS_KEY_SECRET = os.environ.get('ALIBABA_CLOUD_ACCESS_KEY_SECRET')
OCR_ENDPOINT = "ocr-api.cn-hangzhou.aliyuncs.com"

# 初始化 OCR 客户端
def create_ocr_client():
    config = open_api_models.Config(
        access_key_id=ACCESS_KEY_ID,
        access_key_secret=ACCESS_KEY_SECRET,
        endpoint=OCR_ENDPOINT
    )
    return ocr_api20210707Client(config)

# 测试调用 OCR 接口
def test_ocr():
    client = create_ocr_client()
    # 使用 OSS 上已成功上传的图片 URL（替换为你的实际 URL）
    oss_url = "https://cjbpq-ocr-bucket.oss-cn-hangzhou.aliyuncs.com/ocr_images/20250928004537_20250928004537_note_image.jpg"
    request = ocr_api_20210707_models.RecognizeAllTextRequest(
        url=oss_url,
        type="General"  # 通用文字识别
    )
    runtime = util_models.RuntimeOptions(connect_timeout=5000, read_timeout=10000)
    try:
        response = client.recognize_all_text_with_options(request, runtime)
        print("完整响应数据：", response)
        # response = client.recognize_all_text_with_options(request, runtime)
        # 打印识别结果
        # print("识别结果：", response.body.data.lines[0].text if response.body.data.lines else "无文字")
    except Exception as e:
        print("OCR 调用失败：", str(e))

if __name__ == '__main__':
    test_ocr()