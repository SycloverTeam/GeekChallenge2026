pragma circom 2.0.0;

// recipe-keccak256: 0xee496a50cabeb25e9d61e34ca88a751709cada7d85844a47825b6d1da5a49f75
// modifiers-keccak256: 0x04aa5fdaa086dc27d1cef5c9e4133061c8bfa47ec223e490135498a7341ca452
// 由 tools/build_reward_circuit.py 生成，请勿手改。
// 链路 53 条　物料 38 种　公开产物 4 个

template Num2Bits(n) {
    signal input in;
    signal output out[n];
    var lc = 0;
    for (var i = 0; i < n; i++) {
        out[i] <-- (in >> i) & 1;
        out[i] * (out[i] - 1) === 0;
        lc += out[i] * (1 << i);
    }
    lc === in;
}

template IsZero() {
    signal input in;
    signal output out;
    signal inv;
    inv <-- in != 0 ? 1 / in : 0;
    out <== 1 - in * inv;
    in * out === 0;
}

template Reward() {
    signal input l[53];
    signal input mods;
    signal input playerId;
    signal output rate[4];
    signal output usedMask;
    signal output packedL;

    // 倍率 3 bit
    component lb[53];
    for (var j = 0; j < 53; j++) { lb[j] = Num2Bits(3); lb[j].in <== l[j]; }

    // usedMask / packedL
    component lz[53];
    signal used[53];
    for (var j = 0; j < 53; j++) { lz[j] = IsZero(); lz[j].in <== l[j]; used[j] <== 1 - lz[j].out; }
    usedMask <== (1) * used[0] + (2) * used[1] + (4) * used[2] + (8) * used[3] + (16) * used[4] + (32) * used[5] + (64) * used[6] + (128) * used[7] + (256) * used[8] + (512) * used[9] + (1024) * used[10] + (2048) * used[11] + (4096) * used[12] + (8192) * used[13] + (16384) * used[14] + (32768) * used[15] + (65536) * used[16] + (131072) * used[17] + (262144) * used[18] + (524288) * used[19] + (1048576) * used[20] + (2097152) * used[21] + (4194304) * used[22] + (8388608) * used[23] + (16777216) * used[24] + (33554432) * used[25] + (67108864) * used[26] + (134217728) * used[27] + (268435456) * used[28] + (536870912) * used[29] + (1073741824) * used[30] + (2147483648) * used[31] + (4294967296) * used[32] + (8589934592) * used[33] + (17179869184) * used[34] + (34359738368) * used[35] + (68719476736) * used[36] + (137438953472) * used[37] + (274877906944) * used[38] + (549755813888) * used[39] + (1099511627776) * used[40] + (2199023255552) * used[41] + (4398046511104) * used[42] + (8796093022208) * used[43] + (17592186044416) * used[44] + (35184372088832) * used[45] + (70368744177664) * used[46] + (140737488355328) * used[47] + (281474976710656) * used[48] + (562949953421312) * used[49] + (1125899906842624) * used[50] + (2251799813685248) * used[51] + (4503599627370496) * used[52];
    packedL <== (1) * l[0] + (8) * l[1] + (64) * l[2] + (512) * l[3] + (4096) * l[4] + (32768) * l[5] + (262144) * l[6] + (2097152) * l[7] + (16777216) * l[8] + (134217728) * l[9] + (1073741824) * l[10] + (8589934592) * l[11] + (68719476736) * l[12] + (549755813888) * l[13] + (4398046511104) * l[14] + (35184372088832) * l[15] + (281474976710656) * l[16] + (2251799813685248) * l[17] + (18014398509481984) * l[18] + (144115188075855872) * l[19] + (1152921504606846976) * l[20] + (9223372036854775808) * l[21] + (73786976294838206464) * l[22] + (590295810358705651712) * l[23] + (4722366482869645213696) * l[24] + (37778931862957161709568) * l[25] + (302231454903657293676544) * l[26] + (2417851639229258349412352) * l[27] + (19342813113834066795298816) * l[28] + (154742504910672534362390528) * l[29] + (1237940039285380274899124224) * l[30] + (9903520314283042199192993792) * l[31] + (79228162514264337593543950336) * l[32] + (633825300114114700748351602688) * l[33] + (5070602400912917605986812821504) * l[34] + (40564819207303340847894502572032) * l[35] + (324518553658426726783156020576256) * l[36] + (2596148429267413814265248164610048) * l[37] + (20769187434139310514121985316880384) * l[38] + (166153499473114484112975882535043072) * l[39] + (1329227995784915872903807060280344576) * l[40] + (10633823966279326983230456482242756608) * l[41] + (85070591730234615865843651857942052864) * l[42] + (680564733841876926926749214863536422912) * l[43] + (5444517870735015415413993718908291383296) * l[44] + (43556142965880123323311949751266331066368) * l[45] + (348449143727040986586495598010130648530944) * l[46] + (2787593149816327892691964784081045188247552) * l[47] + (22300745198530623141535718272648361505980416) * l[48] + (178405961588244985132285746181186892047843328) * l[49] + (1427247692705959881058285969449495136382746624) * l[50] + (11417981541647679048466287755595961091061972992) * l[51] + (91343852333181432387730302044767688728495783936) * l[52];

    // mods -> bit[7]
    component mb = Num2Bits(7);
    mb.in <== mods;
    signal bit[7];
    for (var k = 0; k < 7; k++) { bit[k] <== mb.out[k]; }

    // 物料平衡（基础 + 词条系数）
    component bal[38];
    bal[0] = Num2Bits(24);   // Ferrium Ore
    bal[0].in <== (30) + (-10) * bit[0] + ((-30) * l[5]);
    bal[1] = Num2Bits(24);   // Yazhen
    bal[1].in <== (60) + ((-30) * l[7]);
    bal[2] = Num2Bits(24);   // Buckflower
    bal[2].in <== (30) + ((-30) * l[8]);
    bal[3] = Num2Bits(24);   // Sandleaf
    bal[3].in <== (30) + ((-30) * l[9] + (-30) * l[10]);
    bal[4] = Num2Bits(24);   // Cuprium Ore
    bal[4].in <== (180) + (-54) * bit[2] + ((-30) * l[29]);
    bal[5] = Num2Bits(24);   // Inergen
    bal[5].in <== (90) + ((-6) * l[15] + (-30) * l[37] + (-6) * l[39] + (-6) * l[40]);
    bal[6] = Num2Bits(24);   // Clean Water
    bal[6].in <== (330) + (165) * bit[2] + ((-30) * l[14] + (-30) * l[15] + (-30) * l[16] + (-30) * l[29] + (-15) * bit[3] * l[29]);
    bal[7] = Num2Bits(24);   // Precipitation Acid
    bal[7].in <== (30) + ((-30) * l[3] + (-30) * l[24] + (-30) * l[31]);
    bal[8] = Num2Bits(24);   // Sewage
    bal[8].in <== (-30) * l[0] + (-30) * l[21] + (30) * l[29] + (30) * l[44];
    bal[9] = Num2Bits(24);   // Xiranite Effluent
    bal[9].in <== (-30) * l[1] + (30) * l[21] + (30) * l[22] + (-30) * l[23];
    bal[10] = Num2Bits(24);   // Inert Xiranite Effluent
    bal[10].in <== (-30) * l[2] + (30) * l[21] + (-120) * l[22];
    bal[11] = Num2Bits(24);   // Xiragen
    bal[11].in <== (-6) * l[3] + (-6) * l[4] + (24) * l[17] + (-36) * l[18] + (-30) * l[19] + (30) * l[20] + (-6) * l[25] + (-6) * l[27] + (-6) * l[33] + (-6) * l[35] + (-60) * l[39] + (-60) * l[41] + (-6) * l[43] + (-6) * l[47] + (-30) * l[48] + (-6) * l[49] + (-6) * l[50];
    bal[12] = Num2Bits(24);   // Acridgen
    bal[12].in <== (30) * l[3] + (-30) * l[4] + (-6) * l[48];
    bal[13] = Num2Bits(24);   // Ferrium
    bal[13].in <== (30) * l[5] + (-30) * l[6];
    bal[14] = Num2Bits(24);   // Ferrium Powder
    bal[14].in <== (30) * l[6] + (-30) * l[44];
    bal[15] = Num2Bits(24);   // Carbon
    bal[15].in <== (60) * l[7] + (30) * l[8] + (30) * l[9] + (-30) * l[11] + (-30) * l[15];
    bal[16] = Num2Bits(24);   // Sandleaf Powder
    bal[16].in <== (90) * l[10] + (-30) * l[12];
    bal[17] = Num2Bits(24);   // Carbon Powder
    bal[17].in <== (60) * l[11] + (-60) * l[12];
    bal[18] = Num2Bits(24);   // Dense Carbon Powder
    bal[18].in <== (30) * l[12] + (-30) * l[13];
    bal[19] = Num2Bits(24);   // Stabilized Carbon
    bal[19].in <== (30) * l[13] + (-60) * l[14];
    bal[20] = Num2Bits(24);   // Xiranite
    bal[20].in <== (30) * l[14] + (30) * l[15] + (-30) * l[16] + (-30) * l[17] + (30) * l[18] + (-60) * l[23] + (-30) * l[38];
    bal[21] = Num2Bits(24);   // Liquid Xiranite
    bal[21].in <== (30) * l[16] + (24) * l[19] + (-36) * l[20] + (-30) * l[21] + (-6) * l[26] + (-6) * l[28] + (-6) * l[34] + (-6) * l[36] + (-6) * l[45] + (-6) * l[46];
    bal[22] = Num2Bits(24);   // Heavy Xiranite
    bal[22].in <== (6) * l[23] + (-30) * l[24] + (-12) * l[25] + (12) * l[27];
    bal[23] = Num2Bits(24);   // Liquid Heavy Xiranite
    bal[23].in <== (30) * l[24] + (12) * l[26] + (-12) * l[28];
    bal[24] = Num2Bits(24);   // Heavy Xiragen
    bal[24].in <== (30) * l[25] + (-30) * l[26] + (-30) * l[27] + (30) * l[28] + (30) * l[39] + (30) * l[41] + (-12) * l[52];
    bal[25] = Num2Bits(24);   // Cuprium
    bal[25].in <== (30) * l[29] + (6) * bit[3] * l[29] + (-30) * l[30] + (-60) * l[33] + (60) * l[35] + (-60) * l[37];
    bal[26] = Num2Bits(24);   // Cuprium Powder
    bal[26].in <== (30) * l[30] + (-30) * l[31];
    bal[27] = Num2Bits(24);   // Cuprium Solution
    bal[27].in <== (30) * l[31] + (-120) * l[32] + (-60) * l[34] + (60) * l[36];
    bal[28] = Num2Bits(24);   // Hetonite Solution
    bal[28].in <== (30) * l[32] + (-60) * l[44] + (-30) * l[45] + (30) * l[46];
    bal[29] = Num2Bits(24);   // Cuprium Gas
    bal[29].in <== (30) * l[33] + (30) * l[34] + (-30) * l[35] + (-30) * l[36] + (-60) * l[40] + (-60) * l[42];
    bal[30] = Num2Bits(24);   // Cuprium Canister
    bal[30].in <== (30) * l[37] + (-30) * l[38];
    bal[31] = Num2Bits(24);   // Separator Core
    bal[31].in <== (60) * l[38] + (-30) * l[39] + (-30) * l[40] + (-60) * l[41] + (-60) * l[42];
    bal[32] = Num2Bits(24);   // Hetonite Gas
    bal[32].in <== (60) * l[40] + (60) * l[42] + (60) * l[43] + (30) * l[45] + (-30) * l[46] + (-60) * l[47] + (-60) * l[48];
    bal[33] = Num2Bits(24);   // Hetonite
    bal[33].in <== (-30) * l[43] + (30) * l[44] + (30) * l[47];
    bal[34] = Num2Bits(24);   // Pyrrolite Gas
    bal[34].in <== (30) * l[48] + (-30) * l[49] + (30) * l[50];
    bal[35] = Num2Bits(24);   // Pyrrolite
    bal[35].in <== (30) * l[49] + (-30) * l[50] + (-30) * l[51];
    bal[36] = Num2Bits(24);   // Pyrrolite Part
    bal[36].in <== (6) * l[51] + (-6) * l[52];
    bal[37] = Num2Bits(24);   // Pyrrolite Component
    bal[37].in <== (6) * l[52];

    // 产物净产出
    rate[0] <== (-30) * l[0] + (-30) * l[21] + (30) * l[29] + (30) * l[44];   // Sewage
    rate[1] <== (-30) * l[1] + (30) * l[21] + (30) * l[22] + (-30) * l[23];   // Xiranite Effluent
    rate[2] <== (-30) * l[2] + (30) * l[21] + (-120) * l[22];   // Inert Xiranite Effluent
    rate[3] <== (6) * l[52];   // Pyrrolite Component

    // minRate：条件性最低产出
    component mr0 = Num2Bits(24);
    mr0.in <== bit[1] * (rate[0] - (30));
    component mr1 = Num2Bits(24);
    mr1.in <== bit[6] * (rate[1] - (30));

    // maxChains：条件性链路数量上限
    component mc0 = Num2Bits(8);
    mc0.in <== bit[5] * ((5) - (used[0] + used[1] + used[2] + used[3] + used[4] + used[5] + used[6] + used[7] + used[8] + used[9] + used[10] + used[11] + used[12] + used[13] + used[14] + used[15] + used[16] + used[17] + used[18] + used[19] + used[20] + used[21] + used[22] + used[23] + used[24] + used[25] + used[26] + used[27] + used[28] + used[29] + used[30] + used[31] + used[32] + used[33] + used[34] + used[35] + used[36] + used[37] + used[38] + used[39] + used[40] + used[41] + used[42] + used[43] + used[44] + used[45] + used[46] + used[47] + used[48] + used[49] + used[50] + used[51] + used[52]));

    // maxLambda：条件性单链上限
    component ml0 = Num2Bits(4);
    ml0.in <== bit[4] * ((1) - l[0]);
    component ml1 = Num2Bits(4);
    ml1.in <== bit[4] * ((1) - l[1]);
    component ml2 = Num2Bits(4);
    ml2.in <== bit[4] * ((1) - l[2]);
    component ml3 = Num2Bits(4);
    ml3.in <== bit[4] * ((1) - l[3]);
    component ml4 = Num2Bits(4);
    ml4.in <== bit[4] * ((1) - l[4]);
    component ml5 = Num2Bits(4);
    ml5.in <== bit[4] * ((1) - l[5]);
    component ml6 = Num2Bits(4);
    ml6.in <== bit[4] * ((1) - l[6]);
    component ml7 = Num2Bits(4);
    ml7.in <== bit[4] * ((1) - l[7]);
    component ml8 = Num2Bits(4);
    ml8.in <== bit[4] * ((1) - l[8]);
    component ml9 = Num2Bits(4);
    ml9.in <== bit[4] * ((1) - l[9]);
    component ml10 = Num2Bits(4);
    ml10.in <== bit[4] * ((1) - l[10]);
    component ml11 = Num2Bits(4);
    ml11.in <== bit[4] * ((1) - l[11]);
    component ml12 = Num2Bits(4);
    ml12.in <== bit[4] * ((1) - l[12]);
    component ml13 = Num2Bits(4);
    ml13.in <== bit[4] * ((1) - l[13]);
    component ml14 = Num2Bits(4);
    ml14.in <== bit[4] * ((1) - l[14]);
    component ml15 = Num2Bits(4);
    ml15.in <== bit[4] * ((1) - l[15]);
    component ml16 = Num2Bits(4);
    ml16.in <== bit[4] * ((1) - l[16]);
    component ml17 = Num2Bits(4);
    ml17.in <== bit[4] * ((1) - l[17]);
    component ml18 = Num2Bits(4);
    ml18.in <== bit[4] * ((1) - l[18]);
    component ml19 = Num2Bits(4);
    ml19.in <== bit[4] * ((1) - l[19]);
    component ml20 = Num2Bits(4);
    ml20.in <== bit[4] * ((1) - l[20]);
    component ml21 = Num2Bits(4);
    ml21.in <== bit[4] * ((1) - l[21]);
    component ml22 = Num2Bits(4);
    ml22.in <== bit[4] * ((1) - l[22]);
    component ml23 = Num2Bits(4);
    ml23.in <== bit[4] * ((1) - l[23]);
    component ml24 = Num2Bits(4);
    ml24.in <== bit[4] * ((1) - l[24]);
    component ml25 = Num2Bits(4);
    ml25.in <== bit[4] * ((1) - l[25]);
    component ml26 = Num2Bits(4);
    ml26.in <== bit[4] * ((1) - l[26]);
    component ml27 = Num2Bits(4);
    ml27.in <== bit[4] * ((1) - l[27]);
    component ml28 = Num2Bits(4);
    ml28.in <== bit[4] * ((1) - l[28]);
    component ml29 = Num2Bits(4);
    ml29.in <== bit[4] * ((1) - l[29]);
    component ml30 = Num2Bits(4);
    ml30.in <== bit[4] * ((1) - l[30]);
    component ml31 = Num2Bits(4);
    ml31.in <== bit[4] * ((1) - l[31]);
    component ml32 = Num2Bits(4);
    ml32.in <== bit[4] * ((1) - l[32]);
    component ml33 = Num2Bits(4);
    ml33.in <== bit[4] * ((1) - l[33]);
    component ml34 = Num2Bits(4);
    ml34.in <== bit[4] * ((1) - l[34]);
    component ml35 = Num2Bits(4);
    ml35.in <== bit[4] * ((1) - l[35]);
    component ml36 = Num2Bits(4);
    ml36.in <== bit[4] * ((1) - l[36]);
    component ml37 = Num2Bits(4);
    ml37.in <== bit[4] * ((1) - l[37]);
    component ml38 = Num2Bits(4);
    ml38.in <== bit[4] * ((1) - l[38]);
    component ml39 = Num2Bits(4);
    ml39.in <== bit[4] * ((1) - l[39]);
    component ml40 = Num2Bits(4);
    ml40.in <== bit[4] * ((1) - l[40]);
    component ml41 = Num2Bits(4);
    ml41.in <== bit[4] * ((1) - l[41]);
    component ml42 = Num2Bits(4);
    ml42.in <== bit[4] * ((1) - l[42]);
    component ml43 = Num2Bits(4);
    ml43.in <== bit[4] * ((1) - l[43]);
    component ml44 = Num2Bits(4);
    ml44.in <== bit[4] * ((1) - l[44]);
    component ml45 = Num2Bits(4);
    ml45.in <== bit[4] * ((1) - l[45]);
    component ml46 = Num2Bits(4);
    ml46.in <== bit[4] * ((1) - l[46]);
    component ml47 = Num2Bits(4);
    ml47.in <== bit[4] * ((1) - l[47]);
    component ml48 = Num2Bits(4);
    ml48.in <== bit[4] * ((1) - l[48]);
    component ml49 = Num2Bits(4);
    ml49.in <== bit[4] * ((1) - l[49]);
    component ml50 = Num2Bits(4);
    ml50.in <== bit[4] * ((1) - l[50]);
    component ml51 = Num2Bits(4);
    ml51.in <== bit[4] * ((1) - l[51]);
    component ml52 = Num2Bits(4);
    ml52.in <== bit[4] * ((1) - l[52]);
}

component main {public [mods, playerId]} = Reward();
