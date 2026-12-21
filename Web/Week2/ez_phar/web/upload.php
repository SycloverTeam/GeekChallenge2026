<?php
if (isset($_FILES['file'])) {
    $content = file_get_contents($_FILES['file']['tmp_name']);
    if (substr($content, 0, 3) !== 'GIF') {
        echo "只允许 GIF 图片";
        exit;
    }
    $newName = bin2hex(random_bytes(16)) . '.gif';
    move_uploaded_file($_FILES['file']['tmp_name'], 'uploads/' . $newName);

    $info   = @getimagesize('uploads/' . $newName);
    $isPhar = (strpos($content, '__HALT_COMPILER') !== false);
    if (!$info || $info[0] > 8000 || $info[1] > 8000 || $isPhar) {
        usleep(500000);
        unlink('uploads/' . $newName);
        echo "不是合法图片，已删除";
    } else {
        echo "上传成功";
    }
    exit;
}
?>
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>上传图片</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<div class="container">
  <h1 style="margin-bottom:28px">上传图片</h1>
  <div class="upload-card">
    <form method="POST" enctype="multipart/form-data">
      <label>选择图片文件</label>
      <input type="file" name="file">
      <button class="btn" type="submit">上传</button>
    </form>
  </div>
</div>
</body>
</html>
