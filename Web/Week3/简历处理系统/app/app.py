import os
import zipfile
import html
from flask import Flask, request, render_template
from werkzeug.utils import secure_filename
from lxml import etree

app = Flask(__name__)
# 配置上传目录与文件大小限制 (2MB)
app.config['UPLOAD_FOLDER'] = '/tmp'
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024


@app.route('/', methods=['GET', 'POST'])
def index():
    error = None
    extracted_text = None

    if request.method == 'POST':
        if 'file' not in request.files:
            return render_template('index.html', error="未找到文件")

        file = request.files['file']
        if file.filename == '':
            return render_template('index.html', error="未选择文件")

        if file and file.filename.endswith('.docx'):

            filename = secure_filename(file.filename)
            if not filename:
                filename = "upload.docx"

            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)

            try:

                with zipfile.ZipFile(file_path, 'r') as zip_ref:
                    if 'docProps/core.xml' not in zip_ref.namelist():
                        raise Exception("文档缺少元数据文件(docProps/core.xml)")
                    xml_content = zip_ref.read('docProps/core.xml')



                parser = etree.XMLParser(resolve_entities=True, load_dtd=True, no_network=True)
                root = etree.fromstring(xml_content, parser=parser)


                namespaces = {'dc': 'http://purl.org/dc/elements/1.1/'}
                creator_element = root.find('.//dc:creator', namespaces)

                if creator_element is not None and creator_element.text:

                    author_name = html.escape(creator_element.text)
                    extracted_text = f"成功提取简历作者信息：{author_name}"
                else:
                    extracted_text = "解析成功，但未在元数据中找到作者(Author)信息。"

            except Exception as e:

                error = "文档属性解析异常，请检查文件是否为标准的 docx 格式。"
            finally:
                
                if os.path.exists(file_path):
                    os.remove(file_path)
        else:
            error = "系统提示：仅支持 .docx 文件格式！"

    return render_template('index.html', error=error, extracted_text=extracted_text)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)