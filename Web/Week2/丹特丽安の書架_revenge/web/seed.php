<?php
// 每次启动把中文列写成规范字节，并写入本队 FLAG。
//
// UNHEX() 直接写字节：MySQL 镜像初始化时若发生字符集误判，中文会被双重编码
// （'Andhrímnir' -> 'AndhrÃ­mnir'），表现为按书名搜不到。每次启动都自愈一次。
//
// 用 root 连接：写数据需要 UPDATE，而应用自己用的 reader 只有 SELECT。
declare(strict_types=1);

mysqli_report(MYSQLI_REPORT_OFF);

$host = getenv('DB_HOST') ?: 'db';
$name = getenv('DB_NAME') ?: 'syclover';
$user = getenv('DB_ROOT_USER') ?: 'root';
$pass = getenv('DB_ROOT_PASS') ?: '';
$flag = getenv('FLAG') ?: 'SYC{dev_placeholder_sjsql_revenge}';
$placeholderFlags = [
    1 => 'syc1',
    2 => 'syc2',
    3 => 'syc3',
    4 => 'syc4',
    5 => 'syc5',
];

// [id, title, author, description] 的规范字节，与 db/init.sql 一致
$ROWS = [
    [1, 'e5bf98e58db4e4b98be4b9a6', '756e6b6e6f776e', 'e58699e59ca8e794a8e7949fe995bfe59ca8e586a5e7958ce79a84e5bf98e58db4e4b98be5b79de4b8ade79a84e88aa6e88b87e68980e588b6e68890e79a84e7bab8e4b88ae79a84e5b9bbe4b9a6e38082e4bc9ae590b8e694b6e4bdbfe794a8e88085e68980e68c81e69c89e79a84e5bcbae78388e68385e6849fefbc8ce784b6e5908ee4bba3e69bbfe4bdbfe794a8e88085e8bf9be8a18ce8aeb0e5bf86e38082e4bd86e3808ce5bf98e58db4e4b98be4b9a6e3808de79c9fe6ada3e79a84e794a8e98094efbc8ce698afe4b8bae4ba86e982a3e4ba9be9878de8a681e79a84e8aeb0e5bf86e4b88de887b3e4ba8ee6b890e6b890e98197e5a4b1efbc8ce8808ce5b086e585b6e68a84e5bd95e4ba8ee4b88ae79a84e8aeb0e5bd95e5aa92e4bb8befbc8ce5b9b6e4b88de698afe5a4bae4babae8aeb0e5bf86efbc8ce8808ce698afe4bf9de5ad98e79d80e8aeb0e5bf86e4bdbfe585b6e4b88de8a2abe5bf98e58db4e79a84e5b9bbe4b9a6e38082'],
    [2, 'e79ca0e4b98be4b9a6', '756e6b6e6f776e', 'e4bc9ae8afb1e4bdbfe8afbbe4b9a6e88085e8bf9be585a5e79da1e79ca0e79a84e4b9a6e38082e5a682e69e9ce8afb4e5b086e8bf99e69cace4b9a6e585a8e983a8e8afbbe5ae8ce79a84e8af9defbc8ce5b0b1e4bc9ae999b7e585a5e68c81e7bbade4b880e799bee5b9b4e79a84e995bfe79ca0e4b98be4b8adefbc8ce5b0b1e7ae97e4bb85e4bb85e58faae8afbbe4ba86e587a0e9a1b5e8808ce5b7b2efbc8ce4b99fe4bc9ae695b0e5b9b4e997b4e6b289e79da1e4b88de98692e38082'],
    [3, 'e887b3e9ab98e8b083e79086e586a5e683b3e4b9a6', '416e646872c3ad6d6e6972', 'e8afb8e7a59ee4b98be78e8be5aeabe79a84e58ea8e5b888e38081e5bc82e69599e79a84e9ad94e7a59e20416e646872c3ad6d6e697220e68980e58699e79a84efbc8ce8aeb0e8bdbde79d80e7a681e5bf8ce79a84e69699e79086e69cafe79a84e5b9bbe4b98be4b9a6e38082'],
    [4, 'e8bf9ee79086e4b98be4b9a6', '756e6b6e6f776e', 'e887b3e5b091e698afe8b79de4bb8a203330303020e5b9b4e4bba5e5898defbc8ce59ca8e59cb0e4b8ade6b5b7e99984e8bf91e5858be9878ce789b9e69687e6988ee79a84e7babfe5bda2e69687e5ad97e58699e68890e79a84e4b9a6e38082e8bf9ee79086efbc8ce698afe4b8a4e6a3b5e79bb8e982bbe79a84e6a091efbc8ce9809ae8bf87e6a091e69e9de4b88ee6a091e69e9de79a84e8bf9ee68ea5e4bdbfe4ba92e79bb8e79a84e69ca8e7bab9e79bb8e8bf9ee28094e28094e4b99fe5b0b1e698afe8afb4e3808ce8bf9ee79086e4b98be4b9a6e3808de698afe99b8ce99b84e4b8a4e69cace4b880e4bd93e79a84e5b9bbe4b9a6efbc8ce8808ce4b894e68daee8afb4e883bde4bdbfe4b8a4e69cace4b9a6e79a84e68980e69c89e88085e4ba92e79bb8e7bb93e59088e38082e8aeb0e8bdbde79a84e68daee8afb4e698afe586a5e7958ce7a59ee9bb91e58da1e89282efbc88e4b8bbe7aea1e59292e69cafe79a84e5bc80e58f91efbc8ce6938de7bab5e79d80e9ad94e789a9e79a84e5a49ce4b98be5a5b3e7a59eefbc8ce7a791e5b094e59680e696afe79a84e5ae88e68aa4e7a59eefbc89e79a84e9ad94e69cafe38082e7a791e5b094e59680e696afe79a84e585ace4b8bbe7be8ee78b84e4ba9ae59ba0e4b8bae4b888e5a4abe88bb1e99b84e4bc8ae998bfe5ae8be8838ce58f9be887aae5b7b1e38081e5928ce588abe79a84e5a5b3e4babae7bb93e5a99aefbc8ce4ba8ee698afe588a9e794a8e9bb91e58da1e89282e79a84e9ad94e69cafefbc8ce68a8ae4b888e5a4abe79a84e5a496e98187e5afb9e8b1a1e7a791e790b3e68998e696afe79a84e585ace4b8bbe5928ce585ace4b8bbe79a84e788b6e78e8be6b4bbe6b4bbe783a7e6adbbe4ba86e38082'],
    [5, 'e79dbfe699bae4b98be4b9a6', '756e6b6e6f776e', 'e697a0e5908de79a84e68b89e4b881e99d92e5b9b4e68980e692b0efbc8ce794a8e69da5e5bc95e5afbce587bae5ada9e5ad90e4bbace79a84e88491e983a8e6bd9ce883bde79a84e4b9a6e38082e4b9a6e4b88ae8aeb0e8bdbde79d80e4bb96e4bbace794a8e69da5e59fb9e585bbe696b0e79a84e5b7abe5a5b3e7a59ee5aeabe697b6e68980e4bdbfe794a8e79a84e38081e697a9e5b7b2e5a4b1e4bca0e79a84e68a80e69cafe38082e4b9a6e4b8ade79a84e59bbee6a188efbc8ce5b0b1e698afe883bde5a49fe4bba5e5908ee5a4a9e6898be6aeb5e5bbbae69e84e6bf80e58f91e6bd9ce883bde79a84e7a59ee7bb8fe68ea5e7bbade7bd91e7bb9cefbc8ce4b88de8bf87e58faae99990e4ba8ee5b09ae69caae58f91e882b2e5ae8ce585a8e79a84e5ada9e5ad90e88491e983a8e6898de69c89e794a8e38082'],
    [6, 'e8bfb7e5aeabe59bbee4b9a6e9a686', '64616e74616c69616e', 'e4b9a6e69eb6e69c80e6b7b1e5a484e79a84e982a3e4b880e5868cefbc8ce68daee8afb4e7bfbbe588b0e69c80e5908ee4b880e9a1b5e79a84e4babae983bde6b2a1e69c89e59b9ee69da5e8bf87e38082'],
];

for ($i = 0; $i < 60; $i++) {
    $db = @new mysqli($host, $user, $pass, $name);
    if (!$db->connect_errno) {
        $db->set_charset('utf8mb4');

        // 列名随机：按物理列序取回 [id,title,author,description,syc_flag]
        $c = [];
        $q = "SELECT column_name FROM information_schema.columns
              WHERE table_schema='$name' AND table_name='security'
              ORDER BY ordinal_position";
        if (($r = @$db->query($q)) !== false) {
            while ($row = $r->fetch_row()) { $c[] = $row[0]; }
            $r->free();
        }
        if (count($c) < 5) { $db->close(); sleep(2); continue; }
        [$cid, $ctitle, $cauthor, $cdesc, $cflag] = $c;

        $ok = true;
        foreach ($ROWS as [$id, $t, $a, $d]) {
            $sql = "UPDATE security SET `$ctitle`=UNHEX('$t'), `$cauthor`=UNHEX('$a'), "
                 . "`$cdesc`=UNHEX('$d') WHERE `$cid`=$id";
            if ($db->query($sql) === false) {
                fwrite(STDERR, "[seed] normalize failed: {$db->error}\n");
                $ok = false;
                break;
            }
        }
        if ($ok && ($st = @$db->prepare("UPDATE security SET `$cflag`=? WHERE `$cid`=?")) !== false) {
            foreach ($placeholderFlags as $id => $placeholder) {
                $st->bind_param('si', $placeholder, $id);
                if (!$st->execute()) {
                    $ok = false;
                    break;
                }
            }
            $st->close();
        }

        if ($ok && ($st = @$db->prepare("UPDATE security SET `$cflag`=? WHERE `$cid`=6")) !== false) {
            $st->bind_param('s', $flag);
            if ($st->execute()) {
                fwrite(STDERR, "[seed] normalized + flag applied\n");
                $st->close();
                $db->close();
                exit(0);
            }
            $st->close();
        }
        $db->close();
    }
    sleep(2);
}

fwrite(STDERR, "[seed] gave up waiting for database\n");
exit(1);
