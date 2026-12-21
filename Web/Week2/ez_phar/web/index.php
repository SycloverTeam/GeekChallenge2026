<?php
require_once 'class.php';

if (isset($_GET['file'])) {
    $c = @file_get_contents($_GET['file']);
    if ($c !== false) echo "读取成功"; else echo "读取失败";
    exit;
}
?>
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>图库</title>
<link rel="stylesheet" href="style.css">
</head>
<body>
<div class="container">
  <div class="topbar">
    <h1>图库</h1>
    <a class="btn" href="upload.php">上传图片</a>
  </div>
  <div class="gallery">
    <?php $imgs = glob('uploads/*'); ?>
    <?php if (!$imgs): ?><p class="empty">暂无图片</p><?php endif; ?>
    <?php foreach ($imgs as $img): ?>
      <img src="<?php echo $img; ?>" alt="">
    <?php endforeach; ?>
  </div>
</div>
</body>
</html>
