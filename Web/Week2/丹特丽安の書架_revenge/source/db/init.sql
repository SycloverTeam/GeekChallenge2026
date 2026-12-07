-- 丹特丽安の書架 Revenge（已加护）
-- 与第一题同构，差别只在应用侧的过滤规则
--
-- 列名在建表时用 RAND() 随机生成，每个实例都不一样：
--   * 应用只用 SELECT *，不需要知道列名
--   * 选手无法猜列名，也枚举不到（information_schema 被封）
--   * 因此只能走「无列名注入」——用派生表 select 1,2,3,4,5 给列起别名，
--     再按别名引用；这条路径完全不依赖真实列名
CREATE DATABASE IF NOT EXISTS syclover
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_general_ci;

USE syclover;

SET @c1 = CONCAT('c_', SUBSTRING(MD5(RAND()), 1, 8));
SET @c2 = CONCAT('c_', SUBSTRING(MD5(RAND()), 1, 8));
SET @c3 = CONCAT('c_', SUBSTRING(MD5(RAND()), 1, 8));
SET @c4 = CONCAT('c_', SUBSTRING(MD5(RAND()), 1, 8));
SET @c5 = CONCAT('c_', SUBSTRING(MD5(RAND()), 1, 8));

SET @ddl = CONCAT(
  'CREATE TABLE security (',
  '  `', @c1, '` INT          NOT NULL AUTO_INCREMENT,',
  '  `', @c2, '` VARCHAR(64)  NOT NULL,',
  '  `', @c3, '` VARCHAR(64)  NOT NULL,',
  '  `', @c4, '` TEXT         NOT NULL,',
  '  `', @c5, '` VARCHAR(160) NOT NULL,',
  '  PRIMARY KEY (`', @c1, '`)',
  ') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci'
);
PREPARE stmt FROM @ddl;
EXECUTE stmt;
DEALLOCATE PREPARE stmt;

-- 数据按物理列序写入：id / title / author / description / syc_flag
INSERT INTO security VALUES
    (1, '忘却之书', 'unknown', '写在用生长在冥界的忘却之川中的芦苇所制成的纸上的幻书。会吸收使用者所持有的强烈情感，然后代替使用者进行记忆。但「忘却之书」真正的用途，是为了那些重要的记忆不至于渐渐遗失，而将其抄录于上的记录媒介，并不是夺人记忆，而是保存着记忆使其不被忘却的幻书。', 'syc1'),
    (2, '眠之书', 'unknown', '会诱使读书者进入睡眠的书。如果说将这本书全部读完的话，就会陷入持续一百年的长眠之中，就算仅仅只读了几页而已，也会数年间沉睡不醒。', 'syc2'),
    (3, '至高调理冥想书', 'Andhrímnir', '诸神之王宫的厨师、异教的魔神 Andhrímnir 所写的，记载着禁忌的料理术的幻之书。', 'syc3'),
    (4, '连理之书', 'unknown', '至少是距今 3000 年以前，在地中海附近克里特文明的线形文字写成的书。连理，是两棵相邻的树，通过树枝与树枝的连接使互相的木纹相连——也就是说「连理之书」是雌雄两本一体的幻书，而且据说能使两本书的所有者互相结合。记载的据说是冥界神黑卡蒂（主管咒术的开发，操纵着魔物的夜之女神，科尔喀斯的守护神）的魔术。科尔喀斯的公主美狄亚因为丈夫英雄伊阿宋背叛自己、和别的女人结婚，于是利用黑卡蒂的魔术，把丈夫的外遇对象科琳托斯的公主和公主的父王活活烧死了。', 'syc4'),
    (5, '睿智之书', 'unknown', '无名的拉丁青年所撰，用来引导出孩子们的脑部潜能的书，书上记载着他们用来培养新的巫女神宫时所使用的，早已失传的技术。书中的图案，就是能够以后天手段建构激发潜能的神经接续网络，不过只限于尚未发育完全的孩子脑部才有用。', 'syc5'),
    (6, '迷宫图书馆', 'dantalian', '书架最深处的那一册，据说翻到最后一页的人都没有回来过。', 'SYC{placeholder_6}');

-- 借阅者只能翻书架，翻不了图书管理员的系统目录。
--
-- 注意：mysql 官方镜像初始化时会对 MYSQL_USER 自动执行
--   GRANT ALL PRIVILEGES ON <MYSQL_DATABASE>.* TO '<MYSQL_USER>'@'%'
-- 所以这里必须先 REVOKE 再只授 SELECT，否则账号能 UPDATE / CREATE / DROP，
-- 选手一条 update 就能把 flag 改掉，或者直接把表删了。
CREATE USER IF NOT EXISTS 'reader'@'%' IDENTIFIED WITH mysql_native_password BY 'reader_pw_5f2c9a';
REVOKE ALL PRIVILEGES ON syclover.* FROM 'reader'@'%';
GRANT SELECT ON syclover.* TO 'reader'@'%';
FLUSH PRIVILEGES;
