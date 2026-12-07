<?php
header("Content-Type: text/html; charset=utf-8");

// 设置上传目录
$upload_dir = 'uploads/';
if (!is_dir($upload_dir)) {
    mkdir($upload_dir, 0777, true);
}

$message = '';

if (isset($_POST['submit'])) {
    $file = $_FILES['file'];
    
    if ($file['error'] === UPLOAD_ERR_OK) {
        $filename = $file['name'];
        $tmp_name = $file['tmp_name'];
        $file_size = $file['size'];
        
        // 1. 限制文件大小不超过 1KB (1024 Bytes)
        if ($file_size > 1024) {
            $message = "<div style='color:red;'>[WAF 拦截] 文件体积过大，超出系统限制！</div>";
        } else {
            
            $content = file_get_contents($tmp_name);
            $content_lower = strtolower($content);
            
            if (strpos($content, '<') !== false) {
                $message = "<div style='color:red;'>[WAF 拦截] 检测到恶意字符 `&lt;`，上传被拒绝！</div>";
            } 
            // 拆分判断逻辑，动态输出被拦截的敏感指令
            elseif (strpos($content_lower, 'php_value') !== false) {
                $message = "<div style='color:red;'>[WAF 拦截] 检测到 php_value 敏感配置指令，上传被拒绝！</div>";
            } 
            elseif (strpos($content_lower, 'auto_prepend_file') !== false) {
                $message = "<div style='color:red;'>[WAF 拦截] 检测到 auto_prepend_file 敏感配置指令，上传被拒绝！</div>";
            } 
            elseif (strpos($content_lower, 'auto_append_file') !== false) {
                $message = "<div style='color:red;'>[WAF 拦截] 检测到 auto_append_file 敏感配置指令，上传被拒绝！</div>";
            } 
            else {
                $destination = $upload_dir . basename($filename);
                
                if (move_uploaded_file($tmp_name, $destination)) {
                    $message = "<div style='color:green;'>上传成功！文件保存于: <a target='_blank' href='{$destination}'>{$destination}</a></div>";
                } else {
                    $message = "<div style='color:red;'>Error: 系统异常，文件保存失败。</div>";
                }
            }
        }
    } else {
        $message = "<div style='color:red;'>Error: 请选择一个文件进行上传。</div>";
    }
}
?>

<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>文件上传</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 50px; background-color: #f0f2f5; color: #333; }
        .container { background: #fff; padding: 40px; border-radius: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); max-width: 450px; margin: auto; }
        h2 { color: #1a73e8; text-align: center; margin-bottom: 30px; font-weight: normal; }
        .msg { margin-bottom: 20px; font-weight: bold; text-align: center; font-size: 14px; }
        .upload-form { display: flex; flex-direction: column; gap: 15px; }
        input[type="file"] { border: 1px solid #ccc; padding: 10px; border-radius: 5px; background: #fafafa;}
        input[type="submit"] { background: #1a73e8; color: white; border: none; padding: 12px; border-radius: 5px; cursor: pointer; font-weight: bold; font-size: 16px; transition: background 0.3s; }
        input[type="submit"]:hover { background: #1557b0; }
        a { color: #1a73e8; text-decoration: none; }
        a:hover { text-decoration: underline; }
    </style>
</head>
<body>
    <div class="container">
        <h2>文件上传</h2>
        <div class="msg"><?php echo $message; ?></div>
        
        <form action="" method="post" enctype="multipart/form-data" class="upload-form">
            <input type="file" name="file" id="file" required>
            <input type="submit" name="submit" value="确 认 上 传">
        </form>
    </div>
</body>
</html>