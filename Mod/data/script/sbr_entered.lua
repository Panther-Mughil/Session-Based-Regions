local HIDE_SETS = {
    [2001204000] = {
        632, 635, 692, 742, 906, 907, 908, 915, 916, 963, 967, 1351,
        1361, 1418, 2274, 2276, 2280, 2457, 3661, 3761, 4797, 5405, 5465, 5466,
        5806, 5808, 5811, 5813, 5823, 5939, 5940, 6086, 6117, 6121, 6264, 6610,
        6623, 7085, 7178, 7179, 7180, 7181, 7182, 7281, 7300, 7301, 7303, 7305,
        7425, 7427, 7879, 7880, 7895, 7919, 24768, 24770, 24775, 24792, 24793, 24794,
        24798, 24800, 24801, 24805, 25003, 25005, 25006, 25009, 25019, 25020, 25064, 25126,
        25128, 25224, 25350, 25508, 101254, 101255, 101257, 101258, 101259, 101262, 101270, 101274,
        101275, 101276, 101277, 101278, 101284, 101285, 101286, 101311, 101323, 101339, 101344, 101563,
        101570, 101573, 101642, 102282, 102283, 102284, 114141, 133004, 133030, 133031, 133496, 134614,
        137604, 137605, 137606, 137607, 137608, 137609, 269602, 269835, 500005, 500137, 500138, 500145,
        500149, 500150, 500904, 500905, 500906, 500907, 500908, 500909, 500910, 500911, 500912, 500913,
        500914, 500916, 500949, 500950, 501007, 501008, 501254, 501429, 501637, 531004, 531006, 531007,
        531011, 901005, 901007, 901008, 902298, 902299, 902301, 930075, 930078, 1010136, 1010333, 1010339,
        1010524, 1310006, 1310007, 1310008, 1310055, 1310065, 1310074, 1310075, 1310081, 1310086, 1310096, 1310108,
        1310109, 1310110, 1310111, 1310112, 1310116, 1310302, 1310304, 1310309, 1310317, 1310322, 1310323, 1310328,
        1310329, 1310330, 1310331, 1310410, 1310411, 1310412, 1310413, 1310414, 1310415, 1310511, 1440200, 8855005,
        8855011, 8855015, 8855017, 8855019, 8855051, 8855053, 8855055, 8855081, 8855882, 8855889, 8855906, 8855907,
        8856006, 8856017, 8856018, 8856019, 8856021, 8877200, 8877203, 8877204, 8877306, 8877316, 8877317, 8877330,
        8877331, 8877332, 8877333, 8877334, 8877335, 8877758, 8877760, 8877761, 8877782, 8877950, 8877951, 8877952,
        8877953, 8877954, 8877955, 8877956, 13100434, 13100435, 13100439, 13100442, 13100521, 25000193, 25000194, 102037222,
        600038110, 601126110, 601128120, 601128121, 603336111, 1011921826, 1337500001, 1337500002, 1337500003, 1337500008, 1337500011, 1337500012,
        1337500015, 1337500018, 1337500019, 1337500770, 1337500778, 1337500780, 1337500788, 1337502935, 1337502938, 1337502941, 1337502942, 1337502943,
        1337502944, 1337502945, 1337502946, 1337502947, 1337502948, 1337502949, 1337502950, 1337502951, 1337502952, 1337502953, 1337502954, 1337502969,
        1337502970, 1337502971, 1337502972, 1337502975, 1337502976, 1337502979, 1337504085, 1337504086, 1337504087, 1337504088, 1337504089, 1337504090,
        1337504091, 1337504092, 1337504093, 1337504094, 1337504095, 1337504096, 1337504097, 1337504098, 1337504099, 1337504100, 1337504101, 1337504102,
        1337504103, 1337504104, 1337504105, 1337504397, 1337504399, 1337504400, 1337504402, 1337504404, 1337504407, 1337504409, 1337504897, 1337504913,
        1337504929, 1337504942, 1337504973, 1337505062, 1337505067, 1337505207, 1337506130, 1337506993, 1358000003, 1358000075, 1358000095, 1400000061,
        1400000137, 1400000211, 1400150157, 1400150216, 1400150223, 1400150224, 1400150225, 1400150226, 1400150227, 1400150228, 1400150229, 1400150230,
        1400150231, 1400150232, 1400150233, 1400150235, 1400200002, 1400200003, 1400200008, 1400200009, 1400200016, 1400200017, 1400200172, 1400200176,
        1400200179, 1400201001, 1400201009, 1404005037, 1404005047, 1404005050, 1404005056, 1404005074, 1404422060, 1404422061, 1404422062, 1404422063,
        1404422070, 1404422077, 1404422078, 1404422079, 1404422090, 1404423028, 1404424000, 1440134300, 1440134301, 1440134340, 1440134341, 1440134342,
        1440134380, 1440134430, 1440134446, 1440137004, 1440137006, 1440137008, 1440137110, 1440137111, 1453239050, 1500001002, 1500001192, 1500006071,
        1500010080, 1500010452, 1500010456, 1500010457, 1500010458, 1500010529, 1500010703, 1500010704, 1500010705, 1500010933, 1500010934, 1500011043,
        1500011044, 1500011087, 1500011121, 1500011232, 1500011233, 1500011236, 1500011238, 1500011250, 1500011380, 1500011381, 1500011382, 1500011567,
        1500011680, 1500300010, 1500300071, 1500301089, 1500301095, 1500301202, 1500301323, 1500301411, 1500301440, 1500301744, 1500301839, 1500301899,
        1500302132, 1500302274, 1500302373, 1500302491, 1500302521, 1500302682, 1500302886, 1500303022, 1500303023, 1500303024, 1500303025, 1500303026,
        1500303027, 1500303028, 1500303029, 1500303043, 1500303044, 1500303045, 1500303046, 1500303047, 1500303048, 1500303049, 1500303059, 1500303126,
        1500303271, 1555000079, 1555000164, 1555000259, 1555000278, 1555000602, 1555001128, 1651000212, 1651000350, 1651000354, 1651000357, 1651000370,
        1651000372, 1651000381, 1651000506, 1651000508, 1651000511, 1651000513, 1742004372, 1742004378, 1742004388, 1742004391, 1742004597, 1742006017,
        1742100244, 1742100276, 1742100321, 1742100333, 1742100337, 1742100351, 1742100354, 1742100362, 1742100363, 1742100364, 1742100365, 1742100366,
        1742100367, 1742100424, 1742100449, 1742100524, 1742100544, 1742100549, 1742100602, 1742100603, 1742100606, 1742100607, 1742100617, 1742100620,
        1742100695, 1742101058, 1742102000, 1742102002, 1742102037, 1742102039, 1742102047, 1742102052, 1742102054, 1742102056, 1742102060, 1742102064,
        1742102080, 1742102082, 1742102084, 1742102086, 1742102088, 1742102090, 1742102101, 1742102103, 1742102105, 1742102107, 1742102116, 1742102118,
        1742102120, 1742102122, 1742102126, 1742110051, 1742110092, 1742110094, 1742200041, 1742511801, 1888999369, 1888999380, 1888999390, 1888999396,
        1888999427, 1888999434, 1888999440, 1888999441, 1888999442, 1888999447, 1888999471, 1888999479, 1888999496, 1888999499, 1888999504, 1888999538,
        1888999648, 1888999714, 1888999722, 1888999726, 1888999822, 1888999824, 1888999847, 1888999915, 1900100020, 1900100029, 1900100046, 1900100246,
        1957001165, 1957006500, 1957008402, 1957008412, 1957008421, 1957008432, 1957008452, 1957009017, 1999000009, 1999000010, 1999000059, 1999002001,
        1999002004, 1999002007, 1999002010, 1999002020, 1999002021, 1999002023, 1999002025, 1999002070, 1999002072, 1999002074, 1999002075, 1999002076,
        1999002078, 1999002091, 1999002093, 1999002098, 1999002099, 1999002100, 1999002103, 1999002104, 1999002110, 1999002112, 1999002124, 1999002145,
        1999002146, 1999002147, 1999002164, 1999002169, 1999002219, 1999002257, 1999002259, 1999002260, 1999002262, 1999002310, 1999002376, 1999002385,
        1999002386, 1999002393, 1999002394, 1999003201, 1999003202, 1999003214, 1999003215, 1999003224, 1999003233, 1999003391, 1999003393, 1999003396,
        1999005350, 1999010327, 1999010337, 1999010339, 1999010341, 1999010343, 1999010345, 1999010347, 1999010362, 1999910328, 2000010017, 2000999013,
        2000999101, 2000999163, 2000999602, 2001202020, 2001202027, 2001202028, 2001202029, 2001202030, 2001202037, 2001202038, 2001202039, 2001202040,
        2001202060, 2001202061, 2001202062, 2001202063, 2001202064, 2001202066, 2001202067, 2001202068, 2001202069, 2001202070, 2001202071, 2001202072,
        2001202073, 2001202075, 2001202076, 2001202077, 2001202078, 2001202079, 2001202080, 2001202081, 2001202082, 2001202083, 2001202084, 2001202085,
        2001202086, 2001202087, 2001202088, 2001202089, 2001202090, 2001202091, 2001202092, 2001202093, 2001202094, 2001202095, 2001202096, 2001202097,
        2001202098, 2001202099, 2001202102, 2001202104, 2001202108, 2001202109, 2001202110, 2001202111, 2001202112, 2001202113, 2001202114, 2001202115,
        2001202116, 2001202117, 2001202118, 2001202120, 2001202121, 2001202122, 2001202123, 2001202124, 2001202125, 2001202126, 2001202127, 2001202128,
        2001202129, 2001202130, 2001202131, 2001202132, 2001202133, 2001202134, 2001202135, 2001202136, 2001202137, 2001202138, 2001202139, 2001202140,
        2001202141, 2001202142, 2001202143, 2001202144, 2001202145, 2001202146, 2001202147, 2001202148, 2001202149, 2001202150, 2001202151, 2001202152,
        2001202153, 2001202154, 2001202155, 2001202156, 2001202157, 2001202158, 2001202159, 2001202160, 2001202161, 2001202162, 2001202163, 2001202164,
        2001202166, 2001202167, 2001202168, 2001202169, 2001202170, 2001202171, 2001202172, 2001202173, 2001202174, 2001202175, 2001202176, 2001202177,
        2001202178, 2001202179, 2001202180, 2001202181, 2001202182, 2001202183, 2001202184, 2001202185, 2001202186, 2001202187, 2001202200, 2001202242,
        2001202472, 2001202494, 2001202495, 2001202496, 2001229951, 2005001002, 2023071206, 2023072804, 2023081103, 2023081104, 2023081107, 2023081108,
        2023081110, 2023081201, 2024101030, 2031000113, 2031000114, 2031000115, 2031000116, 2031000117, 2031000118, 2031000119, 2031004018, 2031004020,
        2031004022, 2031004024, 2031004026, 2031004030, 2031004031, 2031004155, 2031004156, 2031004157, 2031004158, 2031004159, 2031330000, 2031330001,
        2031330002, 2031330003, 2031330004, 2031330005, 2031330006, 2031330007, 2031330008, 2031330009, 2031330010, 2031330011, 2031330012, 2031330013,
        2031330014, 2031330015, 2031330016, 2031330017, 2031330020, 2031330021, 2031330022, 2031330023, 2031330024, 2031330025, 2031330026, 2031330027,
        2031330028, 2031330029, 2031330031, 2031330033, 2031330035, 2031330036, 2031330040, 2031330041, 2031330042, 2031330043, 2031330044, 2031330045,
        2031330046, 2031330047, 2031330048, 2031330050, 2031330051, 2031330052, 2031330053, 2031330054, 2031330055, 2031330056, 2031330057, 2031330058,
        2031330059, 2031330060, 2031330061, 2031330062, 2031330064, 2031330065, 2031330066, 2031330067, 2031330068, 2031330069, 2031330070, 2031330071,
        2031330072, 2031330073, 2031330074, 2031330075, 2031330076, 2031330077, 2031330078, 2031330079, 2031330080, 2031330081, 2031330082, 2031330083,
        2031330084, 2031330085, 2031330086, 2031330087, 2031330088, 2031330089, 2031330090, 2031330091, 2031330092, 2031330093, 2031330094, 2031330095,
        2031330096, 2031330097, 2031330099, 2031330100, 2031330101, 2031330102, 2031330103, 2031330104, 2031330105, 2031330106, 2031330107, 2031330108,
        2031330109, 2031330111, 2031330112, 2031330113, 2031330114, 2031330115, 2031330116, 2031330117, 2031330118, 2031330119, 2031330120, 2031330121,
        2031330123, 2031330124, 2031330125, 2031330126, 2031330127, 2031330128, 2031330129, 2031330130, 2031330131, 2031330134, 2031330135, 2031330136,
        2031330137, 2031330138, 2031330139, 2031330140, 2031330141, 2031330142, 2031330143, 2031330144, 2031330145, 2031330146, 2031330147, 2031330148,
        2031330149, 2031330150, 2031330151, 2031330152, 2031330153, 2031330154, 2031330155, 2077021001, 2077021011, 2077061001, 2100118246, 2130020030,
        2130020043, 2130020124, 2130020171, 2130020218, 2141010105, 2141010111, 2141010114, 2141010121, 2141010125, 2141010127, 2141010155, 2141010156,
        2141010157, 2141010158, 2141010159, 2143505003, 2143505018, 2143505019, 2143505145, 2143505311, 2143505313, 2143505316, 2143505318, 2143505323,
        2143505328, 2143505333, 2143505334, 2143505335, 2143505344
    },
    [2001202000] = {
        632, 635, 692, 742, 906, 907, 908, 915, 916, 963, 967, 1351,
        1361, 1418, 2274, 2276, 2280, 2457, 3661, 3761, 4797, 5405, 5465, 5466,
        5806, 5808, 5811, 5813, 5823, 5939, 5940, 6086, 6117, 6121, 6264, 6610,
        6623, 7085, 7178, 7179, 7180, 7181, 7182, 7281, 7300, 7301, 7303, 7305,
        7425, 7427, 7879, 7880, 7895, 7919, 24768, 24770, 24775, 24792, 24793, 24794,
        24798, 24800, 24801, 24805, 25003, 25005, 25006, 25009, 25019, 25020, 25064, 25126,
        25128, 25224, 25350, 25508, 101254, 101255, 101257, 101258, 101259, 101262, 101270, 101274,
        101275, 101276, 101277, 101278, 101284, 101285, 101286, 101311, 101323, 101339, 101344, 101563,
        101570, 101573, 101642, 102282, 102283, 102284, 114141, 133004, 133030, 133031, 133496, 134614,
        137604, 137605, 137606, 137607, 137608, 137609, 269602, 269835, 500005, 500137, 500138, 500145,
        500149, 500150, 500904, 500905, 500906, 500907, 500908, 500909, 500910, 500911, 500912, 500913,
        500914, 500916, 500949, 500950, 501007, 501008, 501254, 501429, 501637, 531004, 531006, 531007,
        531011, 901005, 901007, 901008, 902298, 902299, 902301, 930075, 930078, 1010136, 1010333, 1010339,
        1010524, 1310006, 1310007, 1310008, 1310055, 1310065, 1310074, 1310075, 1310081, 1310086, 1310096, 1310108,
        1310109, 1310110, 1310111, 1310112, 1310116, 1310302, 1310304, 1310309, 1310317, 1310322, 1310323, 1310328,
        1310329, 1310330, 1310331, 1310410, 1310411, 1310412, 1310413, 1310414, 1310415, 1310511, 8855005, 8855011,
        8855015, 8855017, 8855019, 8855051, 8855053, 8855055, 8855081, 8855882, 8855889, 8855906, 8855907, 8856006,
        8856017, 8856018, 8856019, 8856021, 8877200, 8877203, 8877204, 8877306, 8877316, 8877317, 8877330, 8877331,
        8877332, 8877333, 8877334, 8877335, 8877758, 8877760, 8877761, 8877782, 8877950, 8877951, 8877952, 8877953,
        8877954, 8877955, 8877956, 13100434, 13100435, 13100439, 13100442, 13100521, 25000193, 25000194, 102037222, 600038110,
        601126110, 601128120, 601128121, 603336111, 1011921826, 1337500001, 1337500002, 1337500003, 1337500008, 1337500011, 1337500012, 1337500015,
        1337500018, 1337500019, 1337500770, 1337500778, 1337500780, 1337500788, 1337502935, 1337502938, 1337502941, 1337502942, 1337502943, 1337502944,
        1337502945, 1337502946, 1337502947, 1337502948, 1337502949, 1337502950, 1337502951, 1337502952, 1337502953, 1337502954, 1337502969, 1337502970,
        1337502971, 1337502972, 1337502975, 1337502976, 1337502979, 1337504085, 1337504086, 1337504087, 1337504088, 1337504089, 1337504090, 1337504091,
        1337504092, 1337504093, 1337504094, 1337504095, 1337504096, 1337504097, 1337504098, 1337504099, 1337504100, 1337504101, 1337504102, 1337504103,
        1337504104, 1337504105, 1337504397, 1337504399, 1337504400, 1337504402, 1337504404, 1337504407, 1337504409, 1337504897, 1337504913, 1337504929,
        1337504942, 1337504973, 1337505062, 1337505067, 1337505207, 1337506130, 1337506993, 1358000003, 1358000075, 1358000095, 1400000061, 1400000137,
        1400000211, 1400150157, 1400150216, 1400150223, 1400150224, 1400150225, 1400150226, 1400150227, 1400150228, 1400150229, 1400150230, 1400150231,
        1400150232, 1400150233, 1400150235, 1400200002, 1400200003, 1400200008, 1400200009, 1400200016, 1400200017, 1400200172, 1400200176, 1400200179,
        1400201001, 1400201009, 1404005037, 1404005047, 1404005050, 1404005056, 1404005074, 1404422060, 1404422061, 1404422062, 1404422063, 1404422070,
        1404422077, 1404422078, 1404422079, 1404422090, 1404423028, 1404424000, 1440134300, 1440134301, 1440134340, 1440134341, 1440134342, 1440134380,
        1440134430, 1440134446, 1440137004, 1440137006, 1440137008, 1440137110, 1440137111, 1453239050, 1500001002, 1500001192, 1500006071, 1500010080,
        1500010452, 1500010456, 1500010457, 1500010458, 1500010529, 1500010703, 1500010704, 1500010705, 1500010933, 1500010934, 1500011043, 1500011044,
        1500011087, 1500011121, 1500011232, 1500011233, 1500011236, 1500011238, 1500011250, 1500011380, 1500011381, 1500011382, 1500011567, 1500011680,
        1500300010, 1500300071, 1500301089, 1500301095, 1500301202, 1500301323, 1500301411, 1500301440, 1500301744, 1500301839, 1500301899, 1500302132,
        1500302274, 1500302373, 1500302491, 1500302521, 1500302682, 1500302886, 1500303022, 1500303023, 1500303024, 1500303025, 1500303026, 1500303027,
        1500303028, 1500303029, 1500303043, 1500303044, 1500303045, 1500303046, 1500303047, 1500303048, 1500303049, 1500303059, 1500303126, 1500303271,
        1555000079, 1555000164, 1555000259, 1555000278, 1555000602, 1555001128, 1651000212, 1651000350, 1651000354, 1651000357, 1651000370, 1651000372,
        1651000381, 1651000506, 1651000508, 1651000511, 1651000513, 1742004372, 1742004378, 1742004388, 1742004391, 1742004597, 1742006017, 1742100244,
        1742100276, 1742100321, 1742100333, 1742100337, 1742100351, 1742100354, 1742100362, 1742100363, 1742100364, 1742100365, 1742100366, 1742100367,
        1742100424, 1742100449, 1742100524, 1742100544, 1742100549, 1742100602, 1742100603, 1742100606, 1742100607, 1742100617, 1742100620, 1742100695,
        1742101058, 1742102000, 1742102002, 1742102037, 1742102039, 1742102047, 1742102052, 1742102054, 1742102056, 1742102060, 1742102064, 1742102080,
        1742102082, 1742102084, 1742102086, 1742102088, 1742102090, 1742102101, 1742102103, 1742102105, 1742102107, 1742102116, 1742102118, 1742102120,
        1742102122, 1742102126, 1742110051, 1742110092, 1742110094, 1742200041, 1742511801, 1888999369, 1888999380, 1888999390, 1888999396, 1888999427,
        1888999434, 1888999440, 1888999441, 1888999442, 1888999447, 1888999471, 1888999479, 1888999496, 1888999499, 1888999504, 1888999538, 1888999648,
        1888999714, 1888999722, 1888999726, 1888999822, 1888999824, 1888999847, 1900100020, 1900100029, 1900100046, 1957001165, 1957006500, 1957008402,
        1957008412, 1957008421, 1957008432, 1957008452, 1957009017, 1999000009, 1999000010, 1999000059, 1999002001, 1999002004, 1999002007, 1999002010,
        1999002020, 1999002021, 1999002023, 1999002025, 1999002070, 1999002072, 1999002074, 1999002075, 1999002076, 1999002078, 1999002091, 1999002093,
        1999002098, 1999002099, 1999002100, 1999002103, 1999002104, 1999002110, 1999002112, 1999002124, 1999002145, 1999002146, 1999002147, 1999002164,
        1999002169, 1999002219, 1999002257, 1999002259, 1999002260, 1999002262, 1999002310, 1999002376, 1999002385, 1999002386, 1999002393, 1999002394,
        1999003201, 1999003202, 1999003214, 1999003215, 1999003224, 1999003233, 1999003391, 1999003393, 1999003396, 1999005350, 1999010327, 1999010337,
        1999010339, 1999010341, 1999010343, 1999010345, 1999010347, 1999010362, 1999910328, 2000010017, 2000999013, 2000999101, 2000999163, 2000999602,
        2001204010, 2001204011, 2001204012, 2001204013, 2001204020, 2001204021, 2001204022, 2001204025, 2001204026, 2001204027, 2001204050, 2001204051,
        2001204052, 2001204053, 2001204054, 2001204055, 2001204056, 2001204057, 2001204058, 2001204059, 2001204060, 2001204061, 2001204062, 2001204063,
        2001204064, 2001204065, 2001204066, 2001204067, 2001204068, 2001204069, 2001204070, 2001204071, 2001204072, 2001204073, 2001204074, 2001204075,
        2001204100, 2001204101, 2001204102, 2001204103, 2001204104, 2001204105, 2001204106, 2001204107, 2001204108, 2001204109, 2001204110, 2001204111,
        2001204112, 2001204113, 2001204114, 2001204115, 2001204116, 2001204117, 2001204118, 2001204120, 2001204121, 2001204122, 2001204123, 2001204124,
        2001204125, 2001204126, 2001204127, 2001204128, 2001204129, 2001204130, 2001204131, 2001204132, 2001204133, 2001204134, 2001204135, 2001204137,
        2001204140, 2001204141, 2001204142, 2001204143, 2001204144, 2001204145, 2001204146, 2001204147, 2001204148, 2001204149, 2001204150, 2001204151,
        2001204152, 2001204153, 2001204155, 2001204160, 2001204161, 2001204162, 2001204165, 2001204166, 2001204167, 2001204168, 2001204169, 2001204170,
        2001204171, 2001204172, 2001204174, 2001204175, 2001204176, 2001204177, 2001204178, 2001204180, 2001204181, 2001204182, 2001204183, 2001204184,
        2001204185, 2001204186, 2001204187, 2001204188, 2001204189, 2001204231, 2001204232, 2001204250, 2001204251, 2001204252, 2001204259, 2001204600,
        2001204601, 2001204602, 2001204603, 2001204604, 2001204605, 2001204606, 2001204610, 2001204611, 2001204612, 2001204613, 2001204614, 2001204615,
        2001204616, 2001204617, 2001204618, 2001204619, 2001204620, 2001204621, 2001204622, 2001229951, 2005001002, 2023071206, 2023072804, 2023081103,
        2023081104, 2023081107, 2023081108, 2023081110, 2023081201, 2024101030, 2031000113, 2031000114, 2031000115, 2031000116, 2031000117, 2031000118,
        2031000119, 2031004018, 2031004020, 2031004022, 2031004024, 2031004026, 2031004030, 2031004031, 2031004155, 2031004156, 2031004157, 2031004158,
        2031004159, 2031330000, 2031330001, 2031330002, 2031330003, 2031330004, 2031330005, 2031330006, 2031330007, 2031330008, 2031330009, 2031330010,
        2031330011, 2031330012, 2031330013, 2031330014, 2031330015, 2031330016, 2031330017, 2031330020, 2031330021, 2031330022, 2031330023, 2031330024,
        2031330025, 2031330026, 2031330027, 2031330028, 2031330029, 2031330031, 2031330033, 2031330035, 2031330036, 2031330040, 2031330041, 2031330042,
        2031330043, 2031330044, 2031330045, 2031330046, 2031330047, 2031330048, 2031330050, 2031330051, 2031330052, 2031330053, 2031330054, 2031330055,
        2031330056, 2031330057, 2031330058, 2031330059, 2031330060, 2031330061, 2031330062, 2031330064, 2031330065, 2031330066, 2031330067, 2031330068,
        2031330069, 2031330070, 2031330071, 2031330072, 2031330073, 2031330074, 2031330075, 2031330076, 2031330077, 2031330078, 2031330079, 2031330080,
        2031330081, 2031330082, 2031330083, 2031330084, 2031330085, 2031330086, 2031330087, 2031330088, 2031330089, 2031330090, 2031330091, 2031330092,
        2031330093, 2031330094, 2031330095, 2031330096, 2031330097, 2031330099, 2031330100, 2031330101, 2031330102, 2031330103, 2031330104, 2031330105,
        2031330106, 2031330107, 2031330108, 2031330109, 2031330111, 2031330112, 2031330113, 2031330114, 2031330115, 2031330116, 2031330117, 2031330118,
        2031330119, 2031330120, 2031330121, 2031330123, 2031330124, 2031330125, 2031330126, 2031330127, 2031330128, 2031330129, 2031330130, 2031330131,
        2031330134, 2031330135, 2031330136, 2031330137, 2031330138, 2031330139, 2031330140, 2031330141, 2031330142, 2031330143, 2031330144, 2031330145,
        2031330146, 2031330147, 2031330148, 2031330149, 2031330150, 2031330151, 2031330152, 2031330153, 2031330154, 2031330155, 2077021001, 2077021011,
        2077061001, 2100118246, 2130020030, 2130020043, 2130020124, 2130020171, 2130020218, 2141010105, 2141010111, 2141010114, 2141010121, 2141010125,
        2141010127, 2141010155, 2141010156, 2141010157, 2141010158, 2141010159, 2143505003, 2143505018, 2143505019, 2143505145, 2143505311, 2143505313,
        2143505316, 2143505318, 2143505323, 2143505328, 2143505333, 2143505334, 2143505335, 2143505344
    },
}
-- Generated by Session Based Regions emit.py. Do not hand edit.
-- Entered-token minter: run only from the ActiveSession-gated
-- entry/hide triggers. Writes entered|<enclave>|<trip>.
-- Save fingerprint: participant + seed + company name, hashed to a short
-- stable hex token. Deterministic across processes (own byte mix, no
-- table tostring, no runtime seed). Getters are pcall-guarded: a part
-- that fails writes "na" and logs, never aborting capture or restore.
-- note_fail/participant_key live here (the log block's copies were moved
-- up): snapshot_read runs before the log block, and Lua locals must be
-- declared before use in the chunk. The log block no longer defines them.
-- HARD RULE (brief 2026-12-14T234500): the run-once marker latch
-- depends ONLY on the unlock and relock API results (the core failures
-- in `fails`). Snapshot, archive, index, cursor, tries, log-rotation,
-- marker-file and fingerprint failures are HOUSEKEEPING: they are
-- logged as note= via note_probe, NEVER as fail=, and they can never
-- hold the marker back. Pinned by test_marker_latch_depends_only_on_
-- unlock_and_relock and the windows-rename harness leg in
-- tests/test_snapshot.py.
local fails = {}
local notes = {}

local function note_fail(guid, err)
    fails[#fails + 1] = { guid, err }
end

-- Housekeeping and optional-probe findings: fingerprint parts, the
-- travelling signal, snapshot/archive/index/tries/log file failures.
-- Logged as note=, NEVER fail=, and they never block the run-once
-- restore marker (HARD RULE above).
local function note_probe(guid, err)
    notes[#notes + 1] = { guid, err }
end

-- Portable replace rename (brief 2026-12-14T234500 fix 1): Windows
-- os.rename refuses to overwrite an existing target ("File exists"),
-- Linux overwrites. Try rename; if it fails and the target exists,
-- remove the target and rename again. Always remove the temp on the
-- caller's fallback path. Defined in the early helpers so the index
-- writer (also early) and every LOG_LUA/WATCH caller share one local.
-- For the archive the old .stale.txt is removed before the rename
-- onto it (see snapshot_archive_stale / the corrupt-archive path).
local function portable_replace(src, dst)
    local r = os.rename(src, dst)
    if r then return true end
    local exists = false
    pcall(function()
        local f = io.open(dst, "r")
        if f then exists = true pcall(function() f:close() end) end
    end)
    if exists then
        local rok = os.remove(dst)
        if rok then
            local r2 = os.rename(src, dst)
            if r2 then return true end
        end
    end
    return false
end

-- Read-before-write unlock (hotfix §3.2): never SetUnlockNet an item
-- that already reads unlocked -- that is what fires the duplicate
-- "new building unlocked" notifications and the lag. Returns true when
-- the item is unlocked at return (already was, or was just granted).
-- Fix #7 (dead GUID): an unresolvable GUID (Get/Set throws) is a
-- note=, never a fail= -- it is dropped from the set and can never
-- hold the restore marker back. Returns (true, "dead") for dead GUIDs
-- so callers count them resolved; genuine failures still fail.
local function unlock_if_locked(g)
    local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
    if ok and (v == true or v == 1) then return true end
    if not ok then
        note_probe(g, "dead_guid:" .. tostring(v))
        return true, "dead"
    end
    local wok, werr = pcall(ts.Unlock.SetUnlockNet, g)
    if wok then return true end
    note_probe(g, "dead_guid:" .. tostring(werr))
    return true, "dead"
end

-- Participant identity: the game company this client belongs to. A marker
-- keyed to it is never honoured by another participant sharing the same
-- installation log folder. Two accessors exist and either may answer: the
-- function alias is the double-Get name (A6 §2.10.1), and Participants also
-- exposes a GetCurrentParticipantID int property. A missing API leaves the
-- key at "?", the old shared behaviour.
local function participant_id()
    local ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetGetCurrentParticipantID then
            return ts.Participants.GetGetCurrentParticipantID()
        end
        return nil
    end)
    if ok and type(id) == "number" then return id, "get" end
    ok, id = pcall(function()
        if ts.Participants and ts.Participants.GetCurrentParticipantID then
            return ts.Participants.GetCurrentParticipantID
        end
        return nil
    end)
    if ok and type(id) == "number" then return id, "property" end
    return nil, "unavailable"
end

local function participant_key()
    local id = participant_id()
    if id then return tostring(id) end
    return "?"
end

-- Log-folder resolution (fix #15), defined early so every reader below
-- can use it: game logs/ first, then Documents/Anno 1800/logs from
-- USERPROFILE/HOME (all pcall'd). Both failing latches no_write for
-- the process: writes stop, the core still runs, nothing loops.
local LOG_STATE = { dir = "logs", alt = nil, no_write = false }
do
    local function try_dir(dir)
        local ok, f = pcall(function() return io.open(dir .. "/sbr_probe.tmp", "a") end)
        if ok and f then
            pcall(function() f:close() end)
            pcall(function() os.remove(dir .. "/sbr_probe.tmp") end)
            return true
        end
        return false
    end
    if not try_dir("logs") then
        local home = nil
        local okh, hv = pcall(function() return os.getenv("USERPROFILE") end)
        if okh and type(hv) == "string" and hv ~= "" then home = hv end
        if not home then
            local okh2, hv2 = pcall(function() return os.getenv("HOME") end)
            if okh2 and type(hv2) == "string" and hv2 ~= "" then home = hv2 end
        end
        if home then
            local alt = home .. "/Documents/Anno 1800/logs"
            if try_dir(alt) then
                LOG_STATE.dir = alt
                LOG_STATE.alt = "logs"
            end
        end
        if LOG_STATE.dir == "logs" then
            -- Primary failed and no alt worked: latch no-write. Reads
            -- still try both spellings below via alt_path().
            LOG_STATE.no_write = true
            LOG_STATE.alt = home and (home .. "/Documents/Anno 1800/logs") or nil
        end
    else
        local okh, hv = pcall(function() return os.getenv("USERPROFILE") end)
        if okh and type(hv) == "string" and hv ~= "" then
            LOG_STATE.alt = hv .. "/Documents/Anno 1800/logs"
        else
            local okh2, hv2 = pcall(function() return os.getenv("HOME") end)
            if okh2 and type(hv2) == "string" and hv2 ~= "" then
                LOG_STATE.alt = hv2 .. "/Documents/Anno 1800/logs"
            end
        end
    end
end

local function alt_path(path)
    -- The same relative file under the OTHER logs folder (fix #15
    -- reader): a file written in one place is found from the other.
    if type(path) ~= "string" then return nil end
    if LOG_STATE.alt and path:sub(1, 5) == "logs/" then
        return LOG_STATE.alt .. path:sub(5)
    end
    if LOG_STATE.dir ~= "logs"
            and path:sub(1, #LOG_STATE.dir + 1) == LOG_STATE.dir .. "/" then
        return "logs" .. path:sub(#LOG_STATE.dir + 1)
    end
    return nil
end

local function write_path(path)
    -- Writes always go to the resolved folder. The emitted constants
    -- still spell "logs/..."; rewrite that prefix when the alternate
    -- folder won. Reads use io_open_any below.
    if LOG_STATE.dir ~= "logs" and type(path) == "string"
            and path:sub(1, 5) == "logs/" then
        return LOG_STATE.dir .. path:sub(5)
    end
    return path
end

local function io_open_any(path, mode)
    -- Read helper (fix #15): primary spelling first, then the other
    -- folder. Returns (handle, actual_path) or nil.
    local ok, f = pcall(function() return io.open(path, mode or "r") end)
    if ok and f then return f, path end
    local alt = alt_path(path)
    if alt then
        local ok2, f2 = pcall(function() return io.open(alt, mode or "r") end)
        if ok2 and f2 then return f2, alt end
    end
    return nil, path
end

local function io_read_head(path)
    local f = io_open_any(path, "r")
    if not f then return nil end
    local ok, head = pcall(function() return f:read("*l") end)
    pcall(function() f:close() end)
    if ok and type(head) == "string" then return head end
    return nil
end

local function marker_exists(path)
    local f = io_open_any(path, "r")
    if f then
        pcall(function() f:close() end)
        return true
    end
    return false
end

local SNAPSHOT_MAX_FILES = 8
local SNAPSHOT_FP_LEVELS = { 15000003, 15000005, 15000006 }

local function snapshot_hash(text)
    -- FNV-1a style byte mix over the concatenated key string, rendered as
    -- eight hex digits. Identical input, identical token, every process.
    local h = 2166136261
    for i = 1, #text do
        h = (h ~ text:byte(i)) * 16777619 % 4294967296
    end
    return string.format("%08x", h)
end

local function snapshot_seed_part()
    local ok, v = pcall(function() return ts.GameSetup.GetRandomSeed() end)
    if ok and v ~= nil then return tostring(v) end
    return "na"
end

local function snapshot_company_part()
    local ok, v = pcall(function() return ts.GameSetup.GetCompanyName() end)
    if ok and v ~= nil and tostring(v) ~= "" then return tostring(v) end
    return "na"
end

-- Per-save ID flags (Part A): 16 invisible FeatureUnlock assets in SBR's
-- reserved band, one bit each, stored in the save's own unlock state.
-- They are in NO hide set, NEVER_UNLOCK, CONTENT_ITEMS or ALWAYS set:
-- any relock of any bit rewrites this save's ID. Read before written.
local SAVEID_FLAGS = { 2001229975, 2001229976, 2001229977, 2001229978, 2001229979, 2001229980, 2001229981, 2001229982, 2001229983, 2001229984, 2001229985, 2001229986, 2001229987, 2001229988, 2001229989, 2001229990 }
local saveid_memory = nil -- ID drawn this pass; Net writes land late.
local saveid_verified = nil

-- Checksum flag (fix #9): SAVEID_CHECK (2001229991) is set only after
-- all 16 data writes of a mint complete. Bit convention: data flags
-- 01..16 carry bits 0..15; the check flag is the written-marker/1-bit
-- confirmation beside them, never part of the value.
local SAVEID_CHECK = 2001229991

local function saveid_read()
    -- All 16 flags read first, then the value. Returns (value, complete,
    -- confirmed): confirmed means the checksum flag also reads unlocked,
    -- i.e. the 16 bits are a whole written ID, not a half-write.
    local value = 0
    local complete = true
    for i = 1, #SAVEID_FLAGS do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(SAVEID_FLAGS[i]) end)
        if not ok then complete = false
        elseif v == true or v == 1 then value = value + (1 << (i - 1)) end
    end
    local cok, cv = pcall(function() return ts.Unlock.GetIsUnlocked(SAVEID_CHECK) end)
    local confirmed = cok and (cv == true or cv == 1)
    return value, complete, confirmed
end

local function saveid_ensure()
    -- Mint on first capture in this save: all locked -> draw 1..65535
    -- (never 0), SetUnlockNet the 1-bits, then the checksum flag LAST,
    -- keep the in-memory value for this pass and verify on a later
    -- pass. Creative never calls this (Part A decision). Fix #9: an
    -- ID is accepted only when the checksum confirms it; a half-written
    -- ID (bits without checksum) is never adopted -- re-mint only when
    -- a read-back confirms ALL 16 data flags locked.
    local read_back, complete, confirmed = saveid_read()
    if read_back ~= 0 and confirmed then
        saveid_memory = read_back
        saveid_verified = complete and 1 or 0
        return read_back
    end
    if saveid_memory then
        -- Drawn earlier this process; Net writes may not have landed.
        local again, complete2, confirmed2 = saveid_read()
        saveid_verified = (again == saveid_memory and complete2 and confirmed2) and 1 or 0
        return saveid_memory
    end
    if read_back ~= 0 and not confirmed then
        -- Half-written from an interrupted mint: bits present, no
        -- checksum. Never adopt; never re-mint over partial bits in
        -- this pass (they may still be landing). Key on "none".
        note_probe("saveid", "half_written_unconfirmed")
        return nil
    end
    local drawn = 0
    local tries = 0
    while drawn == 0 and tries < 8 do
        tries = tries + 1
        local ok, r = pcall(function() return math.random(1, 65535) end)
        if ok and type(r) == "number" then drawn = math.floor(r) end
        if drawn == 0 then
            local ok2, t = pcall(function() return os.time() end)
            if ok2 and type(t) == "number" then drawn = (t % 65535) + 1 end
        end
    end
    if drawn == 0 then drawn = 1 end
    saveid_memory = drawn
    saveid_verified = 0
    for i = 1, #SAVEID_FLAGS do
        if drawn & (1 << (i - 1)) ~= 0 then
            local ok, err = pcall(ts.Unlock.SetUnlockNet, SAVEID_FLAGS[i])
            if not ok then note_fail(SAVEID_FLAGS[i], "saveid_write:" .. tostring(err)) end
        end
    end
    -- Checksum LAST (fix #9): only a completed mint sets it.
    do
        local ok, err = pcall(ts.Unlock.SetUnlockNet, SAVEID_CHECK)
        if not ok then note_fail(SAVEID_CHECK, "saveid_check_write:" .. tostring(err)) end
    end
    return drawn
end

local function saveid_hex()
    local v = saveid_memory or 0
    return string.format("%04x", v)
end

-- Token inputs, logged in short form on capture and on lookup so a
-- mismatch answers itself from the log (brief 2026-12-15T010000 fix 1):
-- seed and company hashes (8 hex) ride as note=token_inputs:... —
-- never the raw values. The seed getter is per-process in game (the
-- cold-restart loss: same saveid c3ec, different token), so neither
-- value may enter the key (fix 2 below). Stored as a LOG_STATE field
-- because sbr_apply.lua is at Lua's 200-main-local limit: a new
-- top-level local there breaks chunk load (caught by the simulator).
do
    LOG_STATE.token_note = function(where)
        local seed = snapshot_seed_part()
        local company = snapshot_company_part()
        if seed == "na" then note_probe("snapshot", "fingerprint_seed:unavailable") end
        if company == "na" then note_probe("snapshot", "fingerprint_company:unavailable") end
        note_probe("snapshot", "token_inputs:"
            .. tostring(where)
            .. " seed=" .. snapshot_hash(seed):sub(1, 8)
            .. " company=" .. snapshot_hash(company):sub(1, 8))
    end
end

local function snapshot_fingerprint()
    -- Key: participant | saveID ONLY (brief fix 2). Seed and company
    -- are per-process/getter-dependent and proved unstable across a
    -- cold restart (owner file 24897f73 never matched the fresh
    -- process token despite saveid=c3ec matching): nothing
    -- process-dependent may enter the key. The saveID is read
    -- (never written) here so restore also keys right; only apply's
    -- capture mints (saveid_ensure before capture). A half-written
    -- ID keys as "none" (its own file, never another save's).
    local id = saveid_memory
    if id == nil then
        -- Fix #9: adopt a read-back ID only when the checksum confirms
        -- it; a half-written ID keys as "none".
        local read_back, _complete, confirmed = saveid_read()
        if read_back ~= 0 and confirmed then id = read_back end
    end
    local idpart = id and string.format("%04x", id) or "none"
    return snapshot_hash(participant_key() .. "|" .. idpart)
end

local function snapshot_fp_levels()
    -- Max-ever population per host level right now, read-only. A level
    -- the game will not answer for is omitted (never invented as 0).
    local out = {}
    for i = 1, #SNAPSHOT_FP_LEVELS do
        local lvl = SNAPSHOT_FP_LEVELS[i]
        local ok, v = pcall(function()
            return ts.Economy.GetMaxReachedPopulationCount(lvl) end)
        if ok and type(v) == "number" then out[lvl] = v end
    end
    return out
end

local function snapshot_fp_line(levels)
    -- "fp=<level>=<count>,..." in emitted level order, deterministic.
    local parts = {}
    for i = 1, #SNAPSHOT_FP_LEVELS do
        local lvl = SNAPSHOT_FP_LEVELS[i]
        local v = levels[lvl]
        if v ~= nil then parts[#parts + 1] = tostring(lvl) .. "=" .. tostring(v) end
    end
    return "fp=" .. table.concat(parts, ",")
end

local function snapshot_fp_parse(line)
    -- Inverse of snapshot_fp_line. Unknown or malformed entries drop out.
    local out = {}
    if type(line) ~= "string" then return out end
    local body = line:match("^fp=(.*)$")
    if not body then return out end
    for pair in body:gmatch("[^,]+") do
        local lvl, cnt = pair:match("^(%d+)=(%-?%d+)$")
        if lvl then out[tonumber(lvl)] = tonumber(cnt) end
    end
    return out
end

local function snapshot_fp_shrunk(recorded, current)
    -- True when any current max-ever count is lower than recorded: the
    -- file belongs to a different save (max-ever only grows within one).
    -- Cold-restart guard (brief 2026-12-15T010000): a level that reads
    -- 0 or is absent on a just-loaded pass is NOT trusted as "shrank"
    -- when the file's token already matches this save: saveid, seed
    -- and company all feed the token; a different save cannot collide
    -- into it. The caller defers on shrink (never consuming the
    -- departure as snapshot=none while this save's file exists) and
    -- logs snapshot_rejected:<reason> for every rejection.
    for lvl, cnt in pairs(recorded) do
        local now = current[lvl]
        if now ~= nil and now < cnt then return true end
    end
    return false
end

-- Cold-restart deferral verdict lives in RESTORE_LUA only (its sole
-- caller): sbr_apply.lua is at Lua's 200-main-local limit, and one
-- more top-level helper there breaks chunk load. See
-- snapshot_defer_verdict in the restore body.

local function snapshot_file_for(key, token)
    return LOG_STATE.dir .. "/sbr_snapshot_" .. tostring(key) .. "_" .. tostring(token) .. ".txt"
end

local SNAPSHOT_INDEX = write_path("logs/sbr_snapshot_index.txt")

local function snapshot_list(key)
    -- (defined early; reads the index file -- see SNAPSHOT_LUA_HELPERS_LATE
    -- spliced after the log block for the cap and re-hide passes)
    -- Every snapshot file for this participant (any fingerprint), with
    -- its header time, for the oldest-first cap. Anno Lua has no
    -- directory listing and io.popen is nil in game, so the writer
    -- keeps an index file (one fingerprint token per line, newest last)
    -- and this reads that. Lines whose files vanished drop out.
    local out = {}
    local ikey = tostring(key)
    local f = io_open_any(SNAPSHOT_INDEX, "r")
    if not f then return out end
    local data = f:read("*a") f:close()
    if type(data) ~= "string" then return out end
    for line in data:gmatch("[^\r\n]+") do
        local k, token = line:match("^(.-)|([^|]*)|?.*$")
        if k == ikey and token and token ~= "" then
            local path = snapshot_file_for(ikey, token)
            if marker_exists(path) then
                local at = 0
                local head = io_read_head(path)
                if head then at = tonumber(head:match("|(%-?%d+)|")) or 0 end
                out[#out + 1] = { path = path, at = at, token = token }
            end
        end
    end
    table.sort(out, function(a, b) return a.at < b.at end)
    return out
end

local function snapshot_index_add(key, token)
    -- Append this capture's token to the index (newest last), stamped
    -- with last-touched time (fix #5): lines are "key|token|touched".
    -- Old two-field lines read touched=0. Deduped so a recapture of
    -- the same save refreshes its position and timestamp.
    local ikey = tostring(key)
    local _nok, now = pcall(function() return os.time() end)
    if not _nok or type(now) ~= "number" then now = 0 end
    if LOG_STATE.no_write then return end
    local kept = {}
    local seen = {}
    local f = io_open_any(SNAPSHOT_INDEX, "r")
    if f then
        local data = f:read("*a") f:close()
        if type(data) == "string" then
            for line in data:gmatch("[^\r\n]+") do
                local k, tk = line:match("^(.-)|([^|]*)|?.*$")
                local id = (k or "") .. "|" .. (tk or "")
                if k == ikey and tk ~= token and not seen[id] then
                    seen[id] = true
                    kept[#kept + 1] = line
                end
            end
        end
    end
    kept[#kept + 1] = ikey .. "|" .. token .. "|" .. tostring(now)
    -- Brief fix 1: index through the portable replace (temp + rename,
    -- remove-target retry, direct write last resort). Housekeeping:
    -- a failure here is note= only (HARD RULE), never fail=.
    local body = table.concat(kept, "\n") .. "\n"
    local tmp = SNAPSHOT_INDEX .. ".tmp"
    local ok, err = pcall(function()
        local out = io.open(tmp, "w")
        if not out then error("cannot open index temp") end
        out:write(body)
        out:close()
        if portable_replace(tmp, SNAPSHOT_INDEX) then return end
        local direct = io.open(SNAPSHOT_INDEX, "w")
        if not direct then error("cannot open index for write") end
        direct:write(body)
        direct:close()
        pcall(function() os.remove(tmp) end)
    end)
    if not ok then note_probe(SNAPSHOT_INDEX, "snapshot_index:" .. tostring(err)) end
end

-- (SNAPSHOT_LUA_HELPERS_LATE follows: cap, spliced after LOG_LUA so
-- marker_now/note_fail/marker_exists are already declared. The re-hide
-- pass lives in the late helpers too, but only apply defines REHIDE_WATCH
-- non-empty; restore/creative emit an empty list. See render_log.)
-- Last-touched map from the index (fix #5): token -> touched time.
-- Falls back to header time when the index has no stamp for it.
local function snapshot_touched_map(key)
    local out = {}
    local f = io_open_any(SNAPSHOT_INDEX, "r")
    if not f then return out end
    local data = f:read("*a") f:close()
    if type(data) ~= "string" then return out end
    for line in data:gmatch("[^\r\n]+") do
        local k, tk, touched = line:match("^(.-)|([^|]*)|(%-?%d+)$")
        if k == tostring(key) and tk then
            out[tk] = tonumber(touched) or 0
        end
    end
    return out
end

-- ---------------------------------------------------------------------------
-- Runtime log and file helpers. Writes logs/sbr.log next to the game's other
-- logs. One line per state change; an identical script+session+branch+marker+
-- failed repeat inside 60 s is skipped, so the 2 s re-fire does not spam.
-- Rotates to logs/sbr.prev.log at 256 KB and keeps one backup. Every file call
-- runs inside pcall(function() ... end), so a missing io or os table cannot
-- break the gate. Create logs/sbr_debug.off to silence it.
--
-- Restore markers are stamped "v2|<signature>|<os.time>". A marker only counts
-- when the signature (script ident + item count) matches and it is younger
-- than MARKER_AGE seconds. Empty, garbled, foreign and stale markers are
-- treated as absent, so a marker that survives a failed removal expires
-- instead of latching a restore off forever.
-- ---------------------------------------------------------------------------
local IDENT = "sbr_entered"
local LOGFILE = "logs/sbr.log"
local LOGBACKUP = "logs/sbr.prev.log"
local LOGCURSOR = "logs/sbr.cursor"
-- LOG_DIR/LOG_ALT_DIR/no_write resolved in the early helpers (fix #15).
-- Repoint the path constants at the resolved folder for writes.
if LOG_STATE.dir ~= "logs" then
    LOGFILE = LOG_STATE.dir .. "/sbr.log"
    LOGBACKUP = LOG_STATE.dir .. "/sbr.prev.log"
    LOGCURSOR = LOG_STATE.dir .. "/sbr.cursor"
end
local LOGLIMIT = 262144
local LOGWINDOW = 60
local MARKER_AGE = 21600
local NAMED_SESSIONS = { 180023, 180025, 112132, 180045, 110934 }
local KNOWN_SESSIONS = {
    [110934] = "Cape Trelawney",
    [112132] = "Enbesa",
    [180023] = "Old World",
    [180025] = "New World",
    [180039] = "World map",
    [180045] = "Arctic",
    [2121100] = "Kingsgrove",
    [133700000] = "Horai",
    [1404000000] = "Orient",
    [1999003005] = "Mayabeque",
    [2001202000] = "Marudia",
    [2001204000] = "Iximil",
    [2030000000] = "Beaufort Bay",
}

-- Startup line identity. BUILD and REGISTRY_HASH come from the registry at
-- emit time; SESSION_COUNT is the number of real sessions in the build.
local BUILD = "0.1.0"
local SESSION_COUNT = 2
local REGISTRY_HASH = "a6634500"

-- fails/note_fail and marker_exists moved up into the snapshot helpers
-- (before LOG_LUA); see SNAPSHOT_LUA_HELPERS. Do not redeclare them here.

local function log_stamp()
    local ok, s = pcall(function() return os.date("!%Y-%m-%d %H:%M:%S") end)
    if ok and type(s) == "string" and s ~= "" then return s end
    return "0000-00-00 00:00:00"
end

local function log_now()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function log_disabled()
    local f = io_open_any("logs/sbr_debug.off", "r")
    if f then
        pcall(function() f:close() end)
        return true
    end
    return false
end

-- ---------------------------------------------------------------- markers --
-- marker_exists moved up into the snapshot helpers (before LOG_LUA).

-- participant_id/participant_key moved up into the snapshot helpers
-- (before LOG_LUA); see SNAPSHOT_LUA_HELPERS.

-- The log form names the accessor that answered, so a broken binding is
-- visible in sbr.log instead of silently sharing a marker.
local function participant_label()
    local id, source = participant_id()
    if id then return tostring(id) .. "(" .. source .. ")" end
    return "?(" .. source .. ")"
end

local function marker_sig_of(count)
    return IDENT .. "|" .. tostring(count) .. "|" .. participant_key()
end

local function marker_now()
    local ok, t = pcall(function() return os.time() end)
    if ok and type(t) == "number" then return t end
    return nil
end

local function marker_valid(path, sig, limit)
    local f = io_open_any(path, "r")
    if not f then return false end
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return false end
    local msig, at = data:match("^v2|(.*)|(%-?%d+)%s*$")
    if not msig or msig ~= sig then return false end
    local n = tonumber(at)
    if not n or n <= 0 then return false end
    local now = marker_now()
    if not now then return false end
    local age = now - n
    if age < 0 or age > limit then return false end
    return true
end

local function marker_write(path, sig, at)
    if LOG_STATE.no_write then return end
    local ok, err = pcall(function()
        local out = io.open(write_path(path), "w")
        if not out then error("cannot open for write") end
        out:write("v2|" .. tostring(sig) .. "|" .. tostring(at) .. "\n")
        out:close()
    end)
    if not ok then note_probe(path, "marker_write:" .. tostring(err)) end
end

-- Removing a marker must never latch a restore off. If the file cannot be
-- deleted, overwrite it with an invalid stamp so the next restore still runs.
-- A failed write here is logged and the age limit bounds the damage.
local function marker_remove(path)
    if LOG_STATE.no_write then return end
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local rok, rerr = os.remove(write_path(path))
        if not rok then error(tostring(rerr or "remove failed")) end
    end)
    if ok then return end
    note_probe(path, "marker_remove:" .. tostring(err))
    marker_write(path, "invalidated", 0)
end

-- -------------------------------------------------------------------- log --
local function log_rotate(path, backup)
    local LOGFILE, LOGBACKUP = path or LOGFILE, backup or LOGBACKUP
    local ok, f = pcall(function() return io.open(LOGFILE, "r") end)
    if not (ok and f) then return end
    local sok, size = pcall(function() return f:seek("end") end)
    pcall(function() f:close() end)
    if not (sok and type(size) == "number" and size >= LOGLIMIT) then return end
    -- Rename first (portable replace). A failed rotation never leaves
    -- the log path missing: the live file stays put.
    portable_replace(LOGFILE, LOGBACKUP)
end

-- Cursor: one "epoch|ident|session|branch|marker|failed=N" line per distinct
-- key, so two modules alternating every 2 s do not overwrite each other's
-- dedup state. It is rewritten through a temp file and renamed into place, so
-- an interrupted write cannot truncate the history.
local function log_state_read(key)
    local f = io_open_any(LOGCURSOR, "r")
    if not f then return nil end
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return nil end
    for line in data:gmatch("[^\r\n]+") do
        local at, k = line:match("^(%-?%d+)|(.*)$")
        if k == key then return tonumber(at) end
    end
    return nil
end

local function log_state_write(at, key)
    if LOG_STATE.no_write then return end
    pcall(function()
        local kept = {}
        local f = io_open_any(LOGCURSOR, "r")
        if f then
            local data = f:read("*a")
            f:close()
            if type(data) == "string" then
                for line in data:gmatch("[^\r\n]+") do
                    local k = line:match("^%-?%d+|(.*)$")
                    if k ~= key then kept[#kept + 1] = line end
                end
            end
        end
        kept[#kept + 1] = tostring(at or 0) .. "|" .. key
        while #kept > 48 do table.remove(kept, 1) end
        local tmp = LOGCURSOR .. ".tmp"
        local out = io.open(tmp, "w")
        if out then
            out:write(table.concat(kept, "\n") .. "\n")
            out:close()
            if not portable_replace(tmp, LOGCURSOR) then
                -- Last resort: write the cursor directly (housekeeping).
                local direct = io.open(LOGCURSOR, "w")
                if direct then
                    direct:write(table.concat(kept, "\n") .. "\n")
                    direct:close()
                end
                pcall(function() os.remove(tmp) end)
            end
        end
    end)
end

local function log_clean(value)
    local s = tostring(value or "")
    s = s:gsub("[%c]", " ")
    s = s:gsub("|", "/")
    if #s > 120 then s = s:sub(1, 120) end
    return s
end

-- Display label for a session GUID. KNOWN_SESSIONS is emitted from emit.py's
-- single KNOWN_SESSION_NAMES dict plus the registered session fragments; this
-- affects LOG TEXT ONLY. It never changes branch, via, marker, item actions,
-- dedupe or rotation, and a GUID not in the table still restores exactly as
-- before and logs as `unregistered`.
local function session_name(num)
    local n = tonumber(num)
    if not n then return tostring(num) end
    local name = KNOWN_SESSIONS[n]
    if name then return tostring(num) .. "(" .. name .. ")" end
    return tostring(num) .. "(unregistered)"
end

-- Per-save trip counter (brief 2026-12-15T003000 req 8): one count
-- per save, incremented on every Enclave entry in apply and carried
-- into the departure line in restore. Stored in LOG_STATE (no new
-- main-chunk local: sbr_apply.lua is at the 200-local limit).
LOG_STATE.trip = LOG_STATE.trip or 0
-- Entered-token helpers (shared apply+restore; on LOG_STATE so no
-- new main-chunk locals). State file, rewritten never appended:
-- "entered|<enclave>|<trip>" or "v0|cleared|0".
LOG_STATE.entered_path = write_path("logs/sbr_entered.txt")
LOG_STATE.session_confirm = LOG_STATE.session_confirm or {}
LOG_STATE.token_read = function()
    local f = io_open_any(LOG_STATE.entered_path, "r")
    if not f then return nil end
    local ok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (ok and type(data) == "string") then return nil end
    local sess, trip = data:match("^entered|(%d+)|(%d+)")
    if not sess then return nil end
    return tonumber(sess), tonumber(trip)
end
LOG_STATE.token_write = function(sess)
    if LOG_STATE.no_write then return end
    pcall(function()
        local out = io.open(LOG_STATE.entered_path, "w")
        if out then
            out:write("entered|" .. tostring(sess) .. "|"
                .. tostring(LOG_STATE.trip or 0) .. "\n")
            out:close()
        end
    end)
end
LOG_STATE.token_clear = function()
    LOG_STATE.session_confirm = {}
    if LOG_STATE.no_write then return end
    pcall(function()
        local out = io.open(LOG_STATE.entered_path, "w")
        if out then out:write("v0|cleared|0\n") out:close() end
    end)
end
-- Peer-session probe (log-only): ts.MetaGameManager.
-- GetActiveSessionGUIDOfPeerInt(i) for i=0..3, each pcall'd.
-- Caveat (Serpens synchronization.md): values can be retained for
-- disconnected peers, so this never proves presence on its own.
-- Local peer index is NOT proven (participant id != PeerInt in
-- general), so all four slots are logged; no behaviour reads them.
LOG_STATE.active_peer_tag = function()
    local parts = {}
    for i = 0, 3 do
        local ok, v = pcall(function()
            return ts.MetaGameManager.GetActiveSessionGUIDOfPeerInt(i) end)
        parts[#parts + 1] = i .. ":" .. (ok and tostring(v) or "?")
    end
    return "active_peer=" .. table.concat(parts, ",")
end
-- Native-event probe and event restore path: register
-- OnSessionEnter/Load/Loaded once per process via a global guard;
-- each callback pcall-wrapped and writes one sbr.log line. Nothing
-- escapes (an escaping callback error can crash silently). Inside
-- OnSessionEnter, session.getSessionGUID() is already the entered
-- (destination) session and is trusted as such; GetActiveSessionGUIDOfPeerInt(0)
-- lags one arrival there, so peer0 is logged as prev= and expected lag
-- still acts. A host entered session calls the one shared restore
-- routine (LOG_STATE.restore_body, set by apply/restore on P.restore)
-- with via=event. Non-callback paths keep their strict agreement rule.
-- Never yields, sleeps or loops unboundedly.
LOG_STATE.native_probe = function()
    pcall(function()
        _G.__sbr_native_probe = _G.__sbr_native_probe or {}
        local P = _G.__sbr_native_probe
        if P.registered then return end
        if not (event and event.OnSessionEnter and event.OnSessionLoad
                and event.OnSessionLoaded) then return end
        local function mk(name)
            return function(a1)
                local ok, err = pcall(function()
                    local payload = "none"
                    if type(a1) == "number" then
                        payload = tostring(a1)
                    elseif type(a1) == "table" then
                        payload = tostring(a1.sessionGUID or "table")
                    end
                    local cur = "?"
                    local _ok, _v = pcall(function()
                        return session.getSessionGUID() end)
                    if _ok and _v ~= nil then cur = tostring(_v) end
                    local peers = LOG_STATE.active_peer_tag()
                    local peer = peers:match("^active_peer=0:([^,]*)") or "?"
                    local line = log_stamp() .. " | " .. IDENT
                        .. " | branch=native_probe"
                        .. " | event=" .. name
                        .. " | payload=" .. payload
                        .. " | session=" .. cur
                        .. " | prev=" .. tostring(peer)
                        .. " | " .. peers
                        .. " | trip=" .. tostring(LOG_STATE.trip or 0)
                    if name == "OnSessionEnter" then
                        -- Decision comparison (log-only): what the
                        -- restore/apply decision WOULD do from inside
                        -- the callback, with the session read there.
                        local dec = "none"
                        local _n = tonumber(cur)
                        if _n then
                            if HIDE_SETS[_n] then dec = "apply"
                            else dec = "restore" end
                        end
                        line = line .. " | decision=" .. dec
                    end
                    pcall(function()
                        local f = io.open(LOGFILE, "a")
                        if f then f:write(line .. "\n") f:close() end
                    end)
                    if name == "OnSessionEnter" then
                        -- Trust the entered session; peer0 is previous.
                        local cur_n = tonumber(cur)
                        if cur_n and cur_n ~= 180039 then
                            local _P = _G.__sbr_native_probe
                            if HIDE_SETS[cur_n] then
                                -- Enclave entry: event-primary entry work
                                -- (record -> hide host menus -> unlock).
                                local _eok, _eerr = false, nil
                                if _P and type(_P.enter) == "function" then
                                    _eok, _eerr = pcall(_P.enter, "event")
                                elseif type(LOG_STATE.apply_entry) == "function" then
                                    _eok, _eerr = pcall(LOG_STATE.apply_entry, "event")
                                end
                                if not _eok then
                                    if _P then _P.failed = true end
                                    pcall(function()
                                        local _f = io.open(LOGFILE, "a")
                                        if _f then
                                            _f:write(log_stamp() .. " | " .. IDENT
                                                .. " | branch=native_probe_error"
                                                .. " | event=OnSessionEnter.enter"
                                                .. " | err=" .. log_clean(tostring(_eerr)) .. "\n")
                                            _f:close()
                                        end
                                    end)
                                end
                            elseif _P and type(_P.restore) == "function" then
                                pcall(_P.restore, "event")
                            elseif type(LOG_STATE.restore_body) == "function" then
                                pcall(LOG_STATE.restore_body, "event")
                            end
                        end
                    else
                        -- Non-callback events keep the strict agreement
                        -- rule: peer0 matched reality on those passes.
                        local cur_n = tonumber(cur)
                        local peer_n = tonumber(peer)
                        if not (cur_n and peer_n and cur_n == peer_n) then
                            pcall(function()
                                local f = io.open(LOGFILE, "a")
                                if f then
                                    f:write(log_stamp() .. " | " .. IDENT
                                        .. " | branch=restore | via=event"
                                        .. " | reason=session_disagree"
                                        .. " | session=" .. tostring(cur)
                                        .. " | peer0=" .. tostring(peer)
                                        .. " | " .. peers .. "\n")
                                    f:close()
                                end
                            end)
                        end
                    end
                end)
                if not ok then
                    local _P = _G.__sbr_native_probe
                    if _P then _P.failed = true end
                    pcall(function()
                        local f = io.open(LOGFILE, "a")
                        if f then
                            f:write(log_stamp() .. " | " .. IDENT
                                .. " | branch=native_probe_error"
                                .. " | event=" .. name
                                .. " | err=" .. log_clean(tostring(err)) .. "\n")
                            f:close()
                        end
                    end)
                end
            end
        end
        P.callbacks = {
            enter = mk("OnSessionEnter"),
            load = mk("OnSessionLoad"),
            loaded = mk("OnSessionLoaded"),
        }
        table.insert(event.OnSessionEnter, P.callbacks.enter)
        table.insert(event.OnSessionLoad, P.callbacks.load)
        table.insert(event.OnSessionLoaded, P.callbacks.loaded)
        P.registered = true
    end)
end
local function gate_log(sid, branch, via, marker, items, okc, extra)
    if LOG_STATE.no_write then return end
    if log_disabled() then return end
    -- Req 8: every Enclave entry (branch=apply) and every host
    -- departure (branch=restore/creative) writes exactly one line,
    -- never deduped across trips. The cursor key (below) carries
    -- trip=<n>, so a new trip never collides with a prior trip's
    -- identical line; repeats within the same trip still dedupe
    -- for LOGWINDOW seconds (the 2 s re-fire flood stays bounded).
    local _trip = LOG_STATE.trip or 0
    if _trip == 0 then
        -- Restore runs in a separate chunk: recover the counter
        -- apply persisted in the pulse file ("now|trip").
        local _pf = io_open_any(write_path("logs/sbr_apply.pulse"), "r")
        if _pf then
            local _pok, _pdata = pcall(function() return _pf:read("*a") end)
            pcall(function() _pf:close() end)
            if _pok and type(_pdata) == "string" then
                local _pt = tonumber(((_pdata:match("|%-?%d+") or ""):gsub("%D","")))
                if _pt then _trip = _pt LOG_STATE.trip = _pt end
            end
        end
    end
    -- Defensive: skip nils in every list (a holed extra must never crash
    -- the success line -- table.concat raises on a nil element).
    local clean_extra = nil
    if extra then
        clean_extra = {}
        for i = 1, #extra do
            if extra[i] ~= nil then clean_extra[#clean_extra + 1] = tostring(extra[i]) end
        end
    end
    extra = clean_extra
    -- The failed count is part of the key: a successful hide must never mask a
    -- failed one with the same key. With no clock, dedupe is skipped entirely.
    local extra_key = ""
    if extra then extra_key = "|" .. table.concat(extra, "|") end
    local key = IDENT .. "|" .. tostring(sid) .. "|" .. tostring(branch)
        .. "|" .. tostring(marker) .. "|trip=" .. tostring(_trip)
        .. "|failed=" .. tostring(#fails) .. extra_key
    local now = log_now()
    if now then
        local at = log_state_read(key)
        if at and (now - at) < LOGWINDOW then return end
    end
    local parts = {
        log_stamp(),
        IDENT,
        "session=" .. session_name(sid),
        "branch=" .. tostring(branch),
        "via=" .. tostring(via),
        "trip=" .. tostring(_trip),
        "marker=" .. tostring(marker),
        "items=" .. tostring(items),
        "ok=" .. tostring(okc),
        "failed=" .. tostring(#fails),
        LOG_STATE.active_peer_tag(),
    }
    if extra then
        for i = 1, #extra do
            parts[#parts + 1] = extra[i]
        end
    end
    local shown = 0
    for i = 1, #fails do
        if fails[i] and fails[i][1] ~= nil then
            shown = shown + 1
            if shown > 5 then
                parts[#parts + 1] = "..."
                break
            end
            parts[#parts + 1] = "fail=" .. tostring(fails[i][1]) .. ":" .. log_clean(fails[i][2])
        end
    end
    -- Optional-probe findings ride as note= (hotfix): visible, never
    -- counted in failed=, never blocking the marker.
    shown = 0
    for i = 1, #notes do
        if notes[i] and notes[i][1] ~= nil then
            shown = shown + 1
            if shown > 5 then
                parts[#parts + 1] = "..."
                break
            end
            parts[#parts + 1] = "note=" .. tostring(notes[i][1]) .. ":" .. log_clean(notes[i][2])
        end
    end
    local line = table.concat(parts, " | ")
    log_rotate()
    local wrote = false
    pcall(function()
        local f = io.open(LOGFILE, "a")
        if f then
            f:write(line .. "\n")
            f:close()
            wrote = true
        end
    end)
    -- Only remember the line once it was actually appended, so a failed append
    -- cannot suppress the next report.
    if wrote and now then log_state_write(now, key) end
end

-- ---------------------------------------------------------------------------
-- Entry snapshot. Written by sbr_apply (normal mode only) before this entry's
-- first relock, read by sbr_restore on departure. It records every restore
-- ITEMS GUID that read unlocked on entry, so departure can hand back exactly
-- what the player had instead of re-registering completed one-shot triggers
-- (which never refire). File: logs/sbr_snapshot_<participant>_<fingerprint>.txt
-- (one per save, at most SNAPSHOT_MAX_FILES; §5) --
-- header "v1|participant|registry|session|time|count|fingerprint", then
-- "tries=", then "fp=<level>=<count>,..." (max-ever per host level at
-- capture), then GUIDs the same way.
-- The header pattern and both header writers are generated in emit.py from
-- one field list (SNAPSHOT_HEADER_FIELDS), so reader and writer cannot drift.
-- A stale copy is archived next to it as .stale.txt (one copy kept); a
-- fingerprint mismatch is never archived, deleted or overwritten.
-- ---------------------------------------------------------------------------
local function snapshot_dir()
    return LOG_STATE.dir
end

local function snapshot_file(key)
    -- (resolved-folder spelling; legacy bare files still found via
    -- marker_exists alt_path fallback)
    -- Pre-fingerprint name, kept only so the stale archive of an old
    -- build's file still renames. Live snapshots use snapshot_file_for.
    return LOG_STATE.dir .. "/sbr_snapshot_" .. tostring(key) .. ".txt"
end

-- The pattern is emitted from SNAPSHOT_HEADER_FIELDS in emit.py: it matches
-- exactly the header both writers below produce.
local SNAPSHOT_HEADER_PATTERN = "^v1|([^|\r\n]*)|([^|\r\n]*)|([^|\r\n]*)|(%-?%d+)|(%-?%d+)|([^|\r\n]*)%s*\n?"
local SNAPSHOT_STALE_SUFFIX = ".stale"

-- Atomic snapshot write (fix #14 + brief 2026-12-14T234500 fix 1):
-- body to <path>.tmp, portable-replace into place (Windows rename
-- refuses to overwrite: rename, else remove target + rename again,
-- else write path directly as a last resort; always remove the temp).
-- A crash mid-write leaves the old file intact; a torn temp is
-- ignored. `body` is the full file text (header..checksum line).
local function snapshot_write_atomic(path, body)
    if LOG_STATE.no_write then return false, "no_write_latched" end
    path = write_path(path)
    local tmp = path .. ".tmp"
    local ok, err = pcall(function()
        local out = io.open(tmp, "w")
        if not out then error("cannot open temp for write") end
        out:write(body)
        out:close()
        if portable_replace(tmp, path) then return end
        -- Last resort (brief fix 1): write path directly.
        local direct = io.open(path, "w")
        if not direct then error("cannot open path for write") end
        direct:write(body)
        direct:close()
        pcall(function() os.remove(tmp) end)
    end)
    if not ok then
        pcall(function() os.remove(tmp) end)
        return false, err
    end
    return true
end

-- Trailing checksum line (fix #14): "sum=<hash>\n" over everything
-- before it. Hash reuse: the same FNV-1a mix as the fingerprint.
local function snapshot_checksum(body)
    return snapshot_hash(body)
end

local function snapshot_read(key, token)
    -- `token` selects this save's file. With no token (legacy callers and
    -- the tries rewrite of an already-located file) the bare name is
    -- tried; a fingerprinted file is found through its header field.
    -- A file for this participant that does not match the current
    -- token is NEVER adopted (owner ruling 2026-12-15: old-token
    -- files stay untouched); it is logged as token_mismatch instead.
    local path = token and snapshot_file_for(key, token) or snapshot_file(key)
    if not marker_exists(path) and token then
        -- Fall back to scanning this participant's files for the header
        -- fingerprint, so a renamed or retimestamped file still matches.
        for _, entry in ipairs(snapshot_list(key)) do
            local head = io_read_head(entry.path)
            -- head has no newline with *l; take the last field.
            local last = head and head:match(".*|([^|]*)$")
            if last == tostring(token) then path = entry.path break end
        end
    end
    if not marker_exists(path) then
        if token then
            local _any = snapshot_list(key)
            if #_any > 0 then
                note_probe("snapshot",
                    "snapshot_rejected:token_mismatch file=" .. tostring(_any[1].token or "?")
                    .. " now=" .. tostring(token))
            end
        end
        return nil
    end
    local f, actual = io_open_any(path, "r")
    if not f then return nil end
    path = actual
    local rok, data = pcall(function() return f:read("*a") end)
    pcall(function() f:close() end)
    if not (rok and type(data) == "string") then return nil end
    local part, reg, sess, at, count, token = data:match(SNAPSHOT_HEADER_PATTERN)
    if not part or part ~= tostring(key) then return nil end
    if token and token ~= "" and tostring(token) ~= snapshot_fingerprint() then
        -- Another save's file that happens to share this path: never
        -- use it, never delete it; log the mismatch.
        note_probe("snapshot",
            "snapshot_rejected:token_mismatch file=" .. tostring(token)
            .. " now=" .. tostring(snapshot_fingerprint()))
        return nil
    end
    local lines = {}
    for line in data:gmatch("[^\r\n]+") do lines[#lines + 1] = line end
    local guids = {}
    local seen = {}
    -- Line 1 header, line 2 tries=, line 3 fp= (when present), then GUIDs.
    local body_at = 3
    local fp_line = nil
    if lines[3] and lines[3]:find("^fp=", 1, false) then
        fp_line = lines[3]
        body_at = 4
    end
    for i = body_at, #lines do
        local tok = lines[i]
        if tok:match("^%d+$") and not seen[tok] then
            seen[tok] = true
            guids[#guids + 1] = tonumber(tok)
        end
    end
    local tries = tonumber(data:match("\ntries=(%d+)")) or 0
    local pending = data:find("\npending=1", 1, true) ~= nil
    -- Earned-inside GUIDs ride as one trailing line (brief 100000 Part B):
    -- "earned_inside=<g>,<g>,..." after the recorded GUIDs. Absent = none.
    local earned = {}
    local eline = data:match("\nearned_inside=([^\r\n]*)")
    if eline then
        for tok in eline:gmatch("%d+") do earned[#earned + 1] = tonumber(tok) end
    end
    -- Fix #14 validation: count vs body, and the trailing checksum.
    -- A damaged file is corrupt: note=snapshot_corrupt, archive it,
    -- and the caller falls back (fallback= tells the truth).
    local declared = tonumber(count)
    local corrupt = nil
    if declared and #guids ~= declared then
        corrupt = "count:" .. tostring(declared) .. "~" .. tostring(#guids)
    end
    local sumline = data:match("\nsum=([0-9a-f]+)%s*$")
    if sumline then
        local body = data:match("^(.*)\nsum=[0-9a-f]+%s*$")
        if body and snapshot_checksum(body .. "\n") ~= sumline then
            corrupt = corrupt or "checksum"
        end
    end
    if corrupt then
        note_probe(path, "snapshot_corrupt:" .. corrupt)
        pcall(function()
            local stale = path:gsub("%.txt$", SNAPSHOT_STALE_SUFFIX .. ".txt")
            if stale ~= path then
                -- Archive (brief fix 1): remove the old .stale.txt
                -- before renaming onto it (Windows rename refuses).
                pcall(function() os.remove(stale) end)
                portable_replace(path, stale)
            end
        end)
        return nil
    end
    return { file = path, registry = reg, session = sess, at = tonumber(at) or 0,
        fingerprint = token, fp = snapshot_fp_parse(fp_line),
        pending = pending,
        guids = guids, earned = earned, tries = tries }
end

-- Move the live snapshot to its stale archive: logs/sbr_snapshot_<p>.stale.txt
-- (or the fingerprinted twin), replacing the one previous stale copy. Used
-- only when the sentinel state proves the hide set is not applied, so the
-- recorded unlocks belong to a different context (another save or an
-- aborted trip). Never called on a snapshot the current entry still owns,
-- and never on a fingerprint-mismatching file (restore guards that).
local function snapshot_archive_stale(key, token)
    local path = token and snapshot_file_for(key, token) or snapshot_file(key)
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local stale = path:gsub("%.txt$", SNAPSHOT_STALE_SUFFIX .. ".txt")
        if stale == path then error("stale path unchanged") end
        -- Brief fix 1: remove the old .stale.txt before renaming onto
        -- it (Windows os.rename refuses to overwrite), then the
        -- portable replace (second rename attempt after remove).
        pcall(function() os.remove(stale) end)
        if not portable_replace(path, stale) then error("rename failed") end
    end)
    if not ok then note_probe(path, "snapshot_archive:" .. tostring(err)) end
end

local function snapshot_header_line(key, reg, sess, at, count, token)
    -- One writer for every header: the fields are exactly the ones
    -- SNAPSHOT_HEADER_FIELDS names in emit.py, joined the same way.
    return "v1|" .. tostring(key) .. "|" .. tostring(reg) .. "|"
        .. tostring(sess) .. "|" .. tostring(at) .. "|" .. tostring(count)
        .. "|" .. tostring(token or "") .. "\n"
end

-- Body builder shared by every writer (fix #14): header, tries, fp,
-- GUIDs, earned_inside, pending, then the trailing sum= checksum line.
-- Writers go through snapshot_write_atomic (temp + rename).
local function snapshot_body(key, reg, sess, at, token, tries, fp, guids, earned, pending)
    local lines = {}
    lines[#lines + 1] = snapshot_header_line(key, reg, sess, at, #guids, token):gsub("\n$", "")
    lines[#lines + 1] = "tries=" .. tostring(tries or 0)
    lines[#lines + 1] = snapshot_fp_line(fp or snapshot_fp_levels())
    for i = 1, #guids do lines[#lines + 1] = tostring(guids[i]) end
    if earned and #earned > 0 then
        lines[#lines + 1] = "earned_inside=" .. table.concat(earned, ",")
    end
    if pending then lines[#lines + 1] = "pending=1" end
    local body = table.concat(lines, "\n") .. "\n"
    return body .. "sum=" .. snapshot_checksum(body) .. "\n"
end

local function snapshot_write(key, sess, guids)
    LOG_STATE.token_note("capture")
    local token = snapshot_fingerprint()
    local path = snapshot_file_for(key, token)
    local now = marker_now() or 0
    local body = snapshot_body(key, REGISTRY_HASH, sess, now, token, 0,
        snapshot_fp_levels(), guids, nil, false)
    local ok, err = snapshot_write_atomic(path, body)
    if not ok then note_probe(path, "snapshot_write:" .. tostring(err)) end
    if ok then
        snapshot_index_add(key, token)
        -- snapshot_enforce_cap is defined in the late helpers (after
        -- LOG_LUA), so the caller (apply body) runs it. See APPLY_LUA.
    end
    return ok
end

local function snapshot_remove(key, token)
    if LOG_STATE.no_write then return end
    local path = token and snapshot_file_for(key, token) or snapshot_file(key)
    if not marker_exists(path) then return end
    local ok, err = pcall(function()
        local rok, rerr = os.remove(write_path(path))
        if not rok then error(tostring(rerr or "remove failed")) end
    end)
    if ok then return end
    note_probe(path, "snapshot_remove:" .. tostring(err))
    -- Invalidate in place so a stale file never replays twice.
    pcall(function()
        local out = io.open(write_path(path), "w")
        if out then out:write("v0|invalidated|0\n") out:close() end
    end)
end

-- Pending-write latch (fix #3): after restore writes unlocks, the
-- snapshot file gains "pending=1". The restore marker is written only
-- on a LATER pass that reads every written GUID back unlocked (the
-- verify pass). The flag lives in the file, so it survives a reload:
-- a save taken while writes are in flight keeps pending=1, the marker
-- stays absent, and the next arrival retries instead of latching a
-- lost unlock for hours.
local function snapshot_set_pending(key, pending)
    local snap = snapshot_read(key, snapshot_fingerprint())
    if not snap then return end
    local path = snap.file or snapshot_file_for(key, snapshot_fingerprint())
    local now = marker_now() or snap.at or 0
    local body = snapshot_body(key, snap.registry, snap.session, now,
        snap.fingerprint, snap.tries or 0, snap.fp or {}, snap.guids,
        snap.earned, pending)
    local ok, err = snapshot_write_atomic(path, body)
    if not ok then note_probe(path, "snapshot_pending:" .. tostring(err)) end
end

local function snapshot_write_tries(key, tries)
    -- Rewrite the header's tries counter in place, GUIDs untouched, so the
    -- verify budget survives a reload. A missing file is a no-op. The
    -- fingerprint line rides along untouched in its recorded form.
    local path = snapshot_file_for(key, snapshot_fingerprint())
    local snap = snapshot_read(key, snapshot_fingerprint())
    if not snap then return end
    path = snap.file or path
    local now = marker_now() or snap.at or 0
    local body = snapshot_body(key, snap.registry, snap.session, now,
        snap.fingerprint, tries, snap.fp or {}, snap.guids, snap.earned,
        snap.pending)
    local ok, err = snapshot_write_atomic(path, body)
    if not ok then note_probe(path, "snapshot_tries:" .. tostring(err)) end
end

local function snapshot_append_earned(key, guids)
    -- Append earned_inside GUIDs (unlocked by game triggers during the
    -- stay, found by the re-hide/full-relock passes) to this save's
    -- snapshot, deduped against the recorded set. Rewrite-in-place like
    -- snapshot_write_tries: header fields and fp line ride along in
    -- recorded form. No snapshot yet: nothing to append to (the entry
    -- capture owns creation); a missing file is a no-op.
    if not guids or #guids == 0 then return end
    local snap = snapshot_read(key, snapshot_fingerprint())
    if not snap then return end
    local seen = {}
    for i = 1, #snap.guids do seen[snap.guids[i]] = true end
    local merged = { (table.unpack or unpack)(snap.earned or {}) }
    for i = 1, #merged do seen[merged[i]] = true end
    local added = 0
    for i = 1, #guids do
        if not seen[guids[i]] then
            seen[guids[i]] = true
            merged[#merged + 1] = guids[i]
            added = added + 1
        end
    end
    if added == 0 then return end
    local path = snap.file or snapshot_file_for(key, snapshot_fingerprint())
    local now = marker_now() or snap.at or 0
    local body = snapshot_body(key, snap.registry, snap.session, now,
        snap.fingerprint, snap.tries or 0, snap.fp or {}, snap.guids,
        merged, snap.pending)
    local ok, err = snapshot_write_atomic(path, body)
    if not ok then note_probe(path, "snapshot_earned:" .. tostring(err)) end
end

local function snapshot_guids(items)
    local got = {}
    for i = 1, #items do
        local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(items[i]) end)
        if ok and (v == true or v == 1) then got[#got + 1] = items[i] end
    end
    return got
end

-- Next-pass verification (cleanup brief 170000 §2). Runs on the next
-- apply, or the next restore arrival, whichever comes first -- never
-- in the pass that wrote the unlocks. Reads recorded + earned_inside
-- back: all true -> delete the file, return verified count. Else retry
-- the missing (read-before-write) up to 3 arrivals, keep the file, and
-- return (verified, missing_count, up to 10 names). Never/content are
-- the caller's lookups, passed in as predicates via `skip(g)`.
local function snapshot_verify_pass(key, skip)
    local snap = snapshot_read(key, snapshot_fingerprint())
    if not snap then return 0, 0, {} end
    local replay = {}
    for i = 1, #snap.guids do replay[#replay + 1] = snap.guids[i] end
    for i = 1, #(snap.earned or {}) do replay[#replay + 1] = snap.earned[i] end
    local verified, still = 0, {}
    for i = 1, #replay do
        local g = replay[i]
        if not (skip and skip(g)) then
            local ok, v = pcall(function() return ts.Unlock.GetIsUnlocked(g) end)
            if ok and (v == true or v == 1) then verified = verified + 1
            else still[#still + 1] = g end
        end
    end
    if #still == 0 then
        -- Fix #3: every written GUID reads back unlocked on this later
        -- pass. Clear pending first (the file is rewritten), then the
        -- caller may latch the restore marker; delete the snapshot.
        snapshot_set_pending(key, false)
        snapshot_remove(key, snap.fingerprint)
        return verified, 0, {}
    end
    local tries = snap.tries or 0
    if tries < 3 then
        for i = 1, #still do
            local ok, err = unlock_if_locked(still[i])
            if not ok then note_fail(still[i], "verify_retry:" .. tostring(err)) end
        end
        snapshot_write_tries(key, tries + 1)
    end
    local names = {}
    for i = 1, math.min(#still, 10) do names[#names + 1] = tostring(still[i]) end
    return verified, #still, names
end

-- Registry-compare verdict for a read snapshot (edge #6):
--   "current"  same build: replay as designed.
--   "changed"  build changed but the save-ID fingerprint matched (the
--              token already embeds participant|saveID|seed|company):
--              still this save's record -- replay only GUIDs present
--              in the current ITEMS, log note=registry_changed.
--   "foreign"  the fingerprint itself mismatched (different save):
--              snapshot_read already refused it (nil). Kept here for
--              the session-field mismatch case below.
local function snapshot_registry_verdict(snap)
    if not snap then return "foreign" end
    if snap.registry ~= REGISTRY_HASH then return "changed" end
    return "current"
end

local function snapshot_state()
    -- "none" with no usable snapshot for THIS save's fingerprint,
    -- "exists" with a parseable one. Never reads lock state: this is the
    -- cheap probe that decides capture vs skip. Another save's file is
    -- invisible here (different name, different token) and untouched.
    local key = participant_key()
    LOG_STATE.token_note("lookup")
    local token = snapshot_fingerprint()
    local snap = snapshot_read(key, token)
    if snap then return "exists", snap end
    return "none", nil
end

local function snapshot_foreign_exists(key)
    -- True when a snapshot file for this participant exists that is NOT
    -- this save's: another save quit inside an Enclave and its file was
    -- kept. Used only to decide archive-vs-keep in apply; never deletes.
    local mine = snapshot_file_for(key, snapshot_fingerprint())
    for _, entry in ipairs(snapshot_list(key)) do
        if entry.path ~= mine then return true end
    end
    return false
end

local function session_guid()
    local active = nil
    pcall(function() active = session.getSessionGUID() end)
    local n = tonumber(active)
    if n then return tostring(n), n end
    return "unknown", nil
end

local function via_for(sid_num)
    for i = 1, #NAMED_SESSIONS do
        if sid_num == NAMED_SESSIONS[i] then return "named" end
    end
    return "generic"
end

-- One load line per build. A missing or stale library is then diagnosable
-- from sbr.log alone. The cursor collapses the 2 s re-fire to at most one
-- line per MARKER_AGE, so a game session logs it once at load.
local function startup_log()
    if log_disabled() then return end
    local key = IDENT .. "|startup|" .. BUILD .. "|" .. REGISTRY_HASH
    local now = log_now()
    if now then
        local at = log_state_read(key)
        if at and (now - at) < MARKER_AGE then return end
    end
    local line = table.concat({
        log_stamp(),
        "sbr",
        "script=" .. IDENT,
        "build=" .. BUILD,
        "sessions=" .. tostring(SESSION_COUNT),
        "registry=" .. REGISTRY_HASH,
        "paths=event,heartbeat",
    }, " | ")
    log_rotate()
    local wrote = false
    pcall(function()
        local f = io.open(LOGFILE, "a")
        if f then
            f:write(line .. "\n")
            f:close()
            wrote = true
        end
    end)
    if wrote and now then log_state_write(now, key) end
end

startup_log()
LOG_STATE.native_probe()
local function snapshot_enforce_cap(key)
    -- Fix #5: evict by LAST-TOUCHED time (index stamp), never by mere
    -- header age, and never evict a file whose session is still an
    -- Enclave (that save is inside a trip and will depart later).
    -- The just-written live file sorts newest by construction.
    local files = snapshot_list(key)
    local touched = snapshot_touched_map(key)
    local _, cur_sess = session_guid()
    local function is_active(entry)
        local head = io_read_head(entry.path)
        if not head then return false end
        local sess = head:match("^v1|[^|]*|[^|]*|([^|]*)|")
        return sess ~= nil and HIDE_SETS[tonumber(sess)] ~= nil
            and tostring(cur_sess) == sess
    end
    table.sort(files, function(a, b)
        local ta = touched[a.token] or a.at or 0
        local tb = touched[b.token] or b.at or 0
        return ta < tb
    end)
    while #files > SNAPSHOT_MAX_FILES do
        -- Find the oldest evictable (not active) entry.
        local idx = nil
        for i = 1, #files do
            if not is_active(files[i]) then idx = i break end
        end
        if not idx then break end -- all active: keep them all
        local oldest = table.remove(files, idx)
        if LOG_STATE.no_write then break end
        local ok, err = pcall(function()
            local rok, rerr = os.remove(write_path(oldest.path))
            if not rok then error(tostring(rerr or "remove failed")) end
        end)
        if not ok then
            note_probe(oldest.path, "snapshot_cap:" .. tostring(err))
            break
        end
    end
end


do local _s, _n = session_guid() if _n and HIDE_SETS[_n] then local _cs, _ct = LOG_STATE.token_read() local _pf = io.open(LOG_STATE.entered_path:gsub('sbr_entered.txt', 'sbr_apply.pulse'), 'r') local _t = LOG_STATE.trip or 0 if _pf then local _d = _pf:read('*a') _pf:close() local _pt = _d and tonumber(((_d:match('|%-?%d+') or ''):gsub('%D',''))) if _pt and _pt > _t then _t = _pt end end _t = _t + 1 LOG_STATE.trip = _t LOG_STATE.token_write(_n) local _tk = marker_now() if _tk and not LOG_STATE.no_write then pcall(function() local _o = io.open(LOG_STATE.entered_path:gsub('sbr_entered.txt', 'sbr_apply.pulse'), 'w') if _o then _o:write(tostring(_tk) .. '|' .. tostring(LOG_STATE.trip) .. '\n') _o:close() end end) end end end
