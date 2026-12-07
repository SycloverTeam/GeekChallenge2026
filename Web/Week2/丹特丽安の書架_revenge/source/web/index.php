<?php
// ── 丹特丽安の書架 Revenge ── 索引已被焚毁 ──────────────
// 藏书检索 · 支持按编号或书名查询
//
// 注意：这里故意保留漏洞（直接把参数拼进 SQL），并故意不回显数据库错误。

declare(strict_types=1);

// 查询出错时只当「没查到」，不要抛异常变成空白页
mysqli_report(MYSQLI_REPORT_OFF);

$DB_HOST = getenv('DB_HOST') ?: 'db';
$DB_NAME = getenv('DB_NAME') ?: 'syclover';
$DB_USER = getenv('DB_USER') ?: 'reader';
$DB_PASS = getenv('DB_PASS') ?: '';

// 列名在建表时随机生成，这里按物理列序取回来：
//   [0]=id  [1]=title  [2]=author  [3]=description  [4]=syc_flag
// 应用侧读 information_schema 和题目封禁它是两回事，互不影响。
function cols(mysqli $db, string $dbName): array
{
    $out = [];
    $q = "SELECT column_name FROM information_schema.columns
          WHERE table_schema='{$dbName}' AND table_name='security'
          ORDER BY ordinal_position";
    if (($r = @$db->query($q)) !== false) {
        while ($row = $r->fetch_row()) { $out[] = $row[0]; }
        $r->free();
    }
    return $out;
}

$input = isset($_GET['id']) ? (string) $_GET['id'] : null;
$output = null;
$state  = 'leaf';
$shown  = '';

if ($input !== null) {
    $shown = $input;

    $mysqli = @new mysqli($DB_HOST, $DB_USER, $DB_PASS, $DB_NAME);
    if ($mysqli->connect_errno) {
        $output = '系统暂时无法查询。';
        $state  = 'down';
    } else {
        $mysqli->set_charset('utf8mb4');

        // 黑名单：空格被直接删掉
        // 想带空格就得换成 /**/ 、Tab(%09) 、换行(%0a) 或括号
        $id = preg_replace('/ /', '', $input);

        // 记录所有藏书结构的总索引，从此不再应答。
        //
        // 这里必须是「检测到就拒绝」，不能是「替换成空串」：
        // 替换式过滤在删掉关键字之后不会回头复查，于是
        //     in[information_schema]formation_schema
        // 中间那截被删掉后正好重新拼成 information_schema（双写绕过）。
        // 改成拒绝式判断后，双写、三重写、任意嵌套都不成立。
        if (stripos($id, 'information_schema') !== false) {
            $output = '未查询到本书相关信息';
            $state  = 'no';
            $mysqli->close();
        } else {
            // 列名是随机的，按列序拼：id 与 title
            $c  = cols($mysqli, $DB_NAME);
            $c1 = $c[0] ?? 'id';
            $c2 = $c[1] ?? 'title';

            $sql = "SELECT * FROM security WHERE `{$c1}`='{$id}' OR `{$c2}`='{$id}' LIMIT 1";

            $res = @$mysqli->query($sql);
            if ($res === false) {
                $output = '未查询到本书相关信息';
                $state  = 'no';
            } else {
                $found  = ($res->num_rows > 0);
                $output = $found ? '该书存在于书架之上' : '未查询到本书相关信息';
                $state  = $found ? 'yes' : 'no';
                $res->free();
            }

            $mysqli->close();
        }
    }
}

// 书架目录：点书名展开/收起介绍（仅前端展示，不参与查询）
$shelf = [
    [
        'title' => '忘却之书',
        'desc'  => [
            '写在用生长在冥界的忘却之川中的芦苇所制成的纸上的幻书。',
            '会吸收使用者所持有的强烈情感，然后代替使用者进行记忆。',
            '但「忘却之书」真正的用途，是为了那些重要的记忆不至于渐渐遗逝，而将其抄录于上的记录媒介，并不是夺人记忆，而是保存着记忆使其不被忘却的幻书。',
        ],
    ],
    [
        'title' => '眠之书',
        'desc'  => [
            '会诱使读书者进入睡眠的书。',
            '如果说将这本书全部读完的话，就会陷入持续一百年的长眠之中，就算仅仅只读了几页而已，也会数年间沉睡不醒。',
        ],
    ],
    [
        'title' => '至高调理冥想书',
        'desc'  => ['诸神之王宫的厨师，异教的魔神 Andhrímnir 所写的，记载着禁忌的料理术的幻之书。'],
    ],
    [
        'title' => '连理之书',
        'desc'  => [
            '至少是距今 3000 年以前，在地中海附近克里特文明的线形文字写成的书。',
            '连理，是两棵相邻的树，通过树枝与树枝的连接使互相的木纹相连——也就是说「连理之书」是雌雄两本一体的幻书，而且据说能使两本书的所有者互相结合。',
            '记载的据说是冥界神黑卡蒂（主管咒术的开发，操纵着魔物的夜之女神。是科尔喀斯的守护神）的魔术，科尔喀斯的公主美狄亚因为丈夫英雄伊阿宋背叛自己和别的女人结婚，于是利用黑卡蒂的魔术把丈夫的外遇对象科琳托斯的公主和公主的父王活活烧死了。',
        ],
    ],
    [
        'title' => '睿智之书',
        'desc'  => [
            '无名的拉丁青年所撰，用来引导出孩子们的脑部潜能的书，书上记载着他们用来培养新的巫女神宫时所使用的，早已失传的技术。',
            '书中的图案，就是能够以后天手段、建构激发潜能的神经接续网络，不过只限于尚未发育完全的孩子脑部才有用。',
        ],
    ],
];
?><!DOCTYPE html>
<html lang="zh-CN" data-mode="archive">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="x-verdict" content="<?= $state === 'yes' ? 'HIT' : 'MISS' ?>">
<title>丹特丽安の書架 · 藏书检索（已加护）</title>
<meta name="theme-color" content="#eee5d3">
<script>
try {
    if (localStorage.getItem('dantalian-view-mode') === 'simple') {
        document.documentElement.dataset.mode = 'simple';
    }
} catch (_) {}
</script>
<link rel="stylesheet" href="assets/style.css?v=20261028-revenge-dual-mode">
</head>
<body>
<main class="reading-room">
    <header class="masthead">
        <a class="wordmark" href="./" aria-label="丹特丽安の書架首页">
            <svg viewBox="0 0 32 32" aria-hidden="true"><path d="M16 7C12 4 7 4 3 5v21c4-1 9-1 13 2 4-3 9-3 13-2V5c-4-1-9-1-13 2Zm0 0v21M7 10h5M7 14h5M20 10h5M20 14h5"/></svg>
            <span>丹特丽安の書架</span>
        </a>
        <div class="header-tools">
            <span class="masthead-note">幻书典藏 · 私人阅览室 / 已加护</span>
            <button class="mode-switch" id="mode-switch" type="button" role="switch" aria-checked="false" aria-label="简洁模式">
                <span>简洁模式</span><span class="mode-track" aria-hidden="true"></span>
            </button>
        </div>
    </header>

    <section class="hero" aria-labelledby="room-title">
        <div class="volume-scene" aria-hidden="true">
            <div class="volume">
                <div class="volume-frame">
                    <span class="cover-kicker">BIBLIOTHECA MYSTICA</span>
                    <svg class="cover-emblem" viewBox="0 0 120 120">
                        <circle cx="60" cy="60" r="43"/><circle cx="60" cy="60" r="36"/>
                        <path d="m60 12 9 32 32 16-32 16-9 32-9-32-32-16 32-16Z"/>
                        <path d="m60 32 7 21 21 7-21 7-7 21-7-21-21-7 21-7Z"/>
                        <circle cx="60" cy="60" r="8"/>
                    </svg>
                    <span class="cover-title">丹特丽安<br>の書架</span>
                    <span class="cover-rule"></span>
                    <span class="cover-caption">DANTALIAN</span>
                    <span class="cover-edition">ARCHIVUM · VOL. I</span>
                </div>
            </div>
            <span class="volume-caption">EX LIBRIS · 幻书藏录</span>
        </div>

        <div class="hero-content">
            <p class="eyebrow"><span></span> BIBLIOTHECA · CATALOGUE SEARCH</p>
            <h1 id="room-title">藏书检索</h1>
        </div>
    </section>

    <section class="query-panel" aria-label="藏书查询与结果">
            <form class="search-form" method="get" action="">
                <label class="lbl" for="id">藏书编号 / 书名 <span>CATALOGUE NO. / TITLE</span></label>
                <div class="search-controls">
                    <input type="text" id="id" name="id" placeholder="输入藏书编号或书名，如 1" autocomplete="off" spellcheck="false"
               value="<?= htmlspecialchars($shown, ENT_QUOTES, 'UTF-8') ?>">
                    <button class="search-button" type="submit">检索藏书 <span aria-hidden="true">&rarr;</span></button>
                </div>
            </form>

        <div class="result-panel">
            <p class="result-label">检索回执 <span>QUERY RESULT</span></p>
            <div id="out" class="verdict <?= $state ?>" role="status" aria-live="polite"><?php
        if ($output === null) {
            echo '等待输入编号。';
        } else {
            echo htmlspecialchars($output, ENT_QUOTES, 'UTF-8');
        }
            ?></div>
        </div>
    </section>

    <section class="shelf" aria-labelledby="shelf-title">
        <div class="section-heading">
            <div><p class="eyebrow">SELECTED VOLUMES</p><h2 id="shelf-title">架上藏书</h2></div>
            <p class="shelf-hint">点击书名，阅览藏书札记 <span aria-hidden="true">&darr;</span></p>
        </div>
        <ul class="book-list">
<?php foreach ($shelf as $i => $book): ?>
            <li class="book">
                <button type="button" class="book-name" aria-expanded="false"
                        aria-controls="desc-<?= $i ?>">
                    <span class="book-number" aria-hidden="true"><?= sprintf('%02d', $i + 1) ?></span>
                    <span class="book-title">《<?= htmlspecialchars($book['title'], ENT_QUOTES, 'UTF-8') ?>》</span>
                    <span class="book-toggle" aria-hidden="true"></span>
                </button>
                <div class="book-desc" id="desc-<?= $i ?>" hidden>
<?php foreach ($book['desc'] as $paragraph): ?>
                    <p><?= htmlspecialchars($paragraph, ENT_QUOTES, 'UTF-8') ?></p>
<?php endforeach; ?>
                </div>
            </li>
<?php endforeach; ?>
        </ul>
    </section>

    <footer>
        <span class="footer-brand"><span class="footer-latin">BIBLIOTHECA MYSTICA <span class="footer-divider">/</span> </span>丹特丽安の書架</span>
        <span>GEEK 2026</span>
    </footer>
</main>

<script>
document.querySelectorAll('.book-name').forEach(function (btn) {
    btn.addEventListener('click', function () {
        var desc = document.getElementById(btn.getAttribute('aria-controls'));
        var open = btn.getAttribute('aria-expanded') === 'true';
        btn.setAttribute('aria-expanded', open ? 'false' : 'true');
        desc.hidden = open;
    });
});

(function () {
    var root = document.documentElement;
    var toggle = document.getElementById('mode-switch');
    var theme = document.querySelector('meta[name="theme-color"]');
    var headerTools = document.querySelector('.header-tools');
    var queryPanel = document.querySelector('.query-panel');

    function setMode(simple) {
        var hadFocus = document.activeElement === toggle;
        root.dataset.mode = simple ? 'simple' : 'archive';
        if (simple) queryPanel.prepend(toggle);
        else headerTools.append(toggle);
        toggle.setAttribute('aria-checked', String(simple));
        theme.setAttribute('content', simple ? '#e8ede9' : '#eee5d3');
        if (hadFocus) toggle.focus({ preventScroll: true });
        try { localStorage.setItem('dantalian-view-mode', root.dataset.mode); } catch (_) {}
    }

    toggle.addEventListener('click', function () {
        setMode(root.dataset.mode !== 'simple');
    });
    setMode(root.dataset.mode === 'simple');
})();
</script>
</body>
</html>
