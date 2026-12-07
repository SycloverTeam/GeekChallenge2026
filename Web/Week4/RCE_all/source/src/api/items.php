<?php
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');

$items = [
    101 => [
        'id' => 101,
        'title' => '复古木质台灯',
        'status' => 'available',
        'owner' => '林先生 · 2 号楼',
        'description' => '搬家整理闲置，灯泡正常，晚上看书刚刚好。',
    ],
    102 => [
        'id' => 102,
        'title' => '周末读完的书',
        'status' => 'available',
        'owner' => '陈女士 · 5 号楼',
        'description' => '想把这本书传给下一位读者，楼下自取。',
    ],
    103 => [
        'id' => 103,
        'title' => '陶土小花盆',
        'status' => 'available',
        'owner' => '周同学 · 3 号楼',
        'description' => '阳台腾位置，适合多肉和小盆栽，希望有人接着养。',
    ],
    104 => [
        'id' => 104,
        'title' => '未发布的旧相机',
        'status' => 'private_draft',
        'owner' => '邻里交换所 · 草稿',
        'description' => '预览入口尚未公开，勿转发。',
        'preview_path' => '/api/media/preview/7d4b1c8e92a6f0435bd0.php',
    ],
];

$id = filter_input(INPUT_GET, 'id', FILTER_VALIDATE_INT);
if ($id === false || $id === null || !isset($items[$id])) {
    http_response_code(404);
    echo json_encode(['error' => 'item_not_found'], JSON_UNESCAPED_UNICODE);
    exit;
}

echo json_encode($items[$id], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
