<?php
declare(strict_types=1);

$items = [
    [
        'title' => '复古木质台灯',
        'tag' => '九成新 · 2 号楼',
        'description' => '搬家整理闲置，灯泡正常，晚上看书刚刚好。',
        'color' => 'lamp',
        'emoji' => '💡',
    ],
    [
        'title' => '周末读完的书',
        'tag' => '保存完好 · 5 号楼',
        'description' => '想把这本书传给下一位读者，楼下自取。',
        'color' => 'book',
        'emoji' => '📚',
    ],
    [
        'title' => '陶土小花盆',
        'tag' => '免费送 · 3 号楼',
        'description' => '阳台腾位置，适合多肉和小盆栽，希望有人接着养。',
        'color' => 'plant',
        'emoji' => '🪴',
    ],
];

$notice = '';
$noticeType = 'success';

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    if (!isset($_FILES['photo']) || $_FILES['photo']['error'] !== UPLOAD_ERR_OK) {
        $notice = '没有收到照片，请重新选择后再试。';
        $noticeType = 'error';
    } else {
        $tmp = $_FILES['photo']['tmp_name'];
        $mime = (new finfo(FILEINFO_MIME_TYPE))->file($tmp);
        $extensions = [
            'image/jpeg' => 'jpg',
            'image/png' => 'png',
            'image/webp' => 'webp',
        ];

        if (!isset($extensions[$mime])) {
            $notice = '目前只支持 JPG、PNG 或 WebP 图片。';
            $noticeType = 'error';
        } else {
            $filename = bin2hex(random_bytes(12)) . '.' . $extensions[$mime];
            $destination = __DIR__ . '/uploads/' . $filename;

            if (move_uploaded_file($tmp, $destination)) {
                $_SESSION['latest_photo'] = '/uploads/' . $filename;
                $notice = '照片已发布到邻里交换所。';
            } else {
                $notice = '照片保存失败，请稍后再试。';
                $noticeType = 'error';
            }
        }
    }
}

function escape(string $value): string
{
    return htmlspecialchars($value, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}
?>
<!doctype html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>邻里交换所 | 给好物找个新家</title>
    <link rel="stylesheet" href="/style.css">
</head>
<body>
<header class="topbar">
    <a class="brand" href="/" aria-label="邻里交换所首页">
        <span class="brand-mark">邻</span>
        <span>邻里交换所 <small>GOOD THINGS, AGAIN</small></span>
    </a>
    <nav aria-label="主导航">
        <a class="active" href="#items">附近好物</a>
        <a href="#lookup">物品编号</a>
    </nav>
    <div class="avatar" aria-label="我的空间">邻</div>
</header>

<main>
    <section class="hero">
        <div class="hero-copy">
            <p class="eyebrow">NOVEMBER 13 · COMMUNITY EXCHANGE</p>
            <h1>给好物一个，<br><em>新的故事。</em></h1>
            <p class="intro">闲置不必落灰。把用不上的东西分享出来，让它在邻里手中继续发挥价值。</p>
            <a class="button button-dark" href="#items">逛逛附近好物 <span aria-hidden="true">↗</span></a>
        </div>
        <div class="hero-art" aria-hidden="true">
            <div class="sun"></div>
            <div class="plate plate-back"></div>
            <div class="plate">
                <div class="noodle-art">🪴</div>
                <span class="leaf leaf-one"></span>
                <span class="leaf leaf-two"></span>
            </div>
            <span class="art-note">PASS IT ON<br>KEEP IT CLOSE</span>
            <span class="art-spark">✳</span>
        </div>
        <div class="hero-stamp">LOCAL<br>FINDS<br>GOOD<br>PEOPLE</div>
    </section>

    <section class="section recipes" id="items">
        <div class="section-heading">
            <div>
                <p class="eyebrow">JUST AROUND THE CORNER</p>
                <h2>邻里新上架</h2>
            </div>
            <span class="section-aside">附近的人，分享附近的好物 <span>✳</span></span>
        </div>
        <div class="recipe-grid">
            <?php foreach ($items as $index => $item): ?>
                <article class="recipe-card">
                    <a href="/api/items.php?id=<?= 101 + $index ?>" aria-label="查看物品编号 <?= 101 + $index ?>">
                    <div class="recipe-image <?= escape($item['color']) ?>">
                        <span class="recipe-number">#<?= 101 + $index ?></span>
                        <span class="recipe-emoji" aria-hidden="true"><?= $item['emoji'] ?></span>
                        <span class="save-icon" aria-hidden="true">♡</span>
                    </div>
                    </a>
                    <div class="recipe-meta"><span><?= escape($item['tag']) ?></span><span>↗</span></div>
                    <h3><?= escape($item['title']) ?></h3>
                    <p><?= escape($item['description']) ?></p>
                </article>
            <?php endforeach; ?>
        </div>
    </section>

    <section class="upload-section" id="lookup">
        <div class="upload-copy">
            <p class="eyebrow">ITEM LOOKUP</p>
            <h2>按编号查看物品</h2>
            <p>每件上架物品都有一个详情编号，输入编号查看状态与预览信息。</p>
        </div>
        <form class="upload-form" method="get" action="/api/items.php">
            <label class="file-picker" for="item-id">
                <span class="file-icon">#</span>
                <span><strong>输入物品编号</strong><small>例如 101、102 或 103</small></span>
                <input id="item-id" name="id" type="number" min="1" value="101" required>
            </label>
            <button class="button button-dark" type="submit">查看物品详情 <span aria-hidden="true">→</span></button>
        </form>
    </section>
</main>

<footer><span>邻里交换所</span><span>让好物继续被需要。</span><span>© 2026</span></footer>
</body>
</html>
