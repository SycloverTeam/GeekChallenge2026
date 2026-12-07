<?php
session_start();

if (empty($_SESSION['ezphp_level1'])) {
    http_response_code(404);
    exit("not found");
}

highlight_file(__FILE__);

if (!isset($_GET['filename'], $_POST['content'])) {
    exit;
}

$filename = $_GET['filename'];
$content = $_POST['content'];

if (!is_string($filename) || !is_string($content)) {
    exit("说了xiexie不喜欢数组。");
}

// hint：普通相对路径会写入站点根目录 /var/www/html/。
$written = @file_put_contents(
    $filename,
    "<?php exit;?>" . $content
);

if ($written === false) {
    exit("写入失败。");
}

echo "xiexie吞了吞口水，他好像知道自己失败了";
?>
