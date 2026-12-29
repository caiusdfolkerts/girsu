"""Reviewed publication IDs with external source identifiers and scope notes."""

BNF = {
    1660995: ("cb41169247d", "title, volume II and 1996"),
    1741846: ("cb39398751r", "title, volume I and 1961"),
    62024: ("cb32008279d", "series title, volume IV, author and 1912"),
    18567: ("cb32156379d", "series title, volume V, author and 1921"),
    17906: ("cb39378392t", "title, excavation year and both parts of volume II"),
    57991: ("cb31467513v", "series title, volume I and 1910"),
    16269: ("cb366198464", "full title, Lafont and 1985"),
    110425: ("cb41140075h", "title, part 1, both authors and 2006"),
    123683: ("cb41140075h", "title, part 2, both authors and 2006"),
    14388: ("cb388708800", "title, Sigrist and 1990"),
    40641: ("cb332172802", "title, date of copying and 1968"),
    42566: ("cb31193858s", "title, Reisner and 1901"),
    172553: ("cb45501930p", "title and Columbia University Libraries collection"),
}

NINO = {
    1648545: ("i", "9789062580651", "9062580653", "65", "1989"),
    39298: ("ii", "9789062580774", "9062580777", "77", "1996"),
}

NISABA = {
    53470: ("3/2", "M. Capitani", "2003"),
    54456: ("7", "F. D’Agostino; F. Pomponio", "2005"),
    110895: ("8", "J. Politi; L. Verderame", "2005"),
    111214: ("10", "P. Paoletti; G. Spada", "2005"),
    137799: ("13", "P. Notizia", "2006"),
    153172: ("17", "F. Pomponio; L. Verderame; S. Altavilla", "2007"),
    137939: ("18", "A. Anastasi; F. Pomponio", "2009"),
    1787464: ("21", "Ran Zadok", "2009"),
    110576: ("22", "Palmiro Notizia", "2009"),
    117519: ("30", "D.I. Owen", "2016"),
    153809: ("31/2", "Sergio Alivernini; Angela Greco", "2019"),
    234847: ("33/1–2", "Tohru Ozaki", "2020"),
    220475: ("34", "Tohru Ozaki; Marcel Sigrist; Sergio Tang", "2023"),
}

SCANS = {
    57991: [("inventairedestab01consuoft", "I")],
    17906: [("p1inventairedestab02consuoft", "II/1"), ("inventairedestab02consuoft", "II/2")],
    18242: [("inventairedestab03consuoft", "III/2")],
    17304: [("haverfordlibrary01bartuoft", "1"), ("haverfordlibrary02bartuoft", "2"),
            ("haverfordlibrary03bartuoft", "3")],
    42566: [("tempelurkundenau00reis", "")],
    30383: [("oldbabyloniantem00laur", "")],
    1648732: [("recueildetablett00thuruoft", "")],
    17696: [("pt2sumeriantable00hussuoft", "II")],
    8213: [("amhersttabletsbe00pinc", "")],
    43123: [("urdynastytablets00niesuoft", "")],
    13235: [("babyloniantablet00pinc", "")],
    37507: [("selectedtempleac00chie", "")],
    1649743: [("comptabilitchal00virogoog", "")],
    1652058: [("earlybabylonianh00rada", "")],
    1655745: [("sealcylindersofw00warduoft", "")],
    231444: [("nouvellesfouille00crosuoft", "")],
    1648044: [("unedynastiechald00jannuoft", "")],
    1666251: [("diesumerischenun00thuruoft", "")],
    1151667: [("tablettesdedrh00genouoft", "")],
    49050: [("selectedtempledo00keisuoft", "")],
    13073: [("sumerianadminist00myhr", "")],
}

ARCHIVE_TERMS = "https://archive.org/about/terms"
ETANA_TERMS = "https://etana.org/coretexts"

# Additional IA records checked by identifier and title, irrespective of how
# current archive.org title-search results are ranked.
ADDITIONAL_SCANS = {
    99: ("cataloguedescyli01muse", "Robarts Library, University of Toronto", "1920",
         "Catalogue des cylindres, cachets et pierres gravées de style oriental. I. Fouilles et missions",
         "Louis Delaporte", "Hachette", "I"),
    1775173: ("tellovingtcampag00parr", "UCLA Library, Preservation Department", "1948",
              "Tello, vingt campagnes de fouilles (1877–1933)", "André Parrot", "Albin Michel", ""),
    1776220: ("catalogueofcolle02sout_0", "Getty Research Institute", "1908",
              "Catalogue of the Collection of Antique Gems Formed by James Ninth Earl of Southesk K.T.",
              "James Carnegie, Earl of Southesk", "Bernard Quaritch", "II"),
}

# DPLA December 2026 provider export, njde.jsonl
# parts 00000 and 00001. The Princeton Theological Seminary online catalogue
# names the same books under two Oppenheim references retained separately.
PRINCETON_BOOKS = {
    101224: ("miscellaneousins00clay_0", "d900bb85653d04aaabd69b2814b8d40d"),
    49050: ("selectedtempledo00keis_0", "ddca5966f90b13f13b3f6cdbe75eac96"),
    1653846: ("catalogueofcunei00oppe", "32fb2ac0ece703de517888ef595c443f"),
    285: ("catalogueofcunei00oppe", "32fb2ac0ece703de517888ef595c443f"),
    42899: ("sumeriantemplere00lutz", "9eef8ed6f240c4b2ca7b9eec6f046080"),
}

# Credits for the actual digitizations and parts used in literature_pages.
# The Yale HLC reissue differs in date from the original publication.
SCAN_CREATORS = {
    57991: ("François Thureau-Dangin", "1910"),
    17906: ("Henri de Genouillac", "1910"),
    18242: ("Henri de Genouillac", "1912"),
    17304: ("George A. Barton", "1918"),
    42566: ("George Andrew Reisner", "1901"),
    30383: ("Robert Julius Lau", "1906"),
    1648732: ("François Thureau-Dangin", "1903"),
    17696: ("Mary Inda Hussey", "1915"),
    8213: ("Theophilus Goldridge Pinches", "1908"),
    43123: ("James Buchanan Nies", "1920"),
    13235: ("Theophilus Goldridge Pinches", "1915"),
    37507: ("Edward Chiera", "1922"),
    1649743: ("Charles Virolleaud", "1903"),
}


def scan_credit(number, part):
    authors, year = SCAN_CREATORS[number]
    if number == 17906 and part == "II/2":
        year = "1911"
    return {"authors": authors, "year": year, "rights_url": ARCHIVE_TERMS}


# These IDs identify the serial. No article DOI follows from an ISSN alone.
JOURNALS = {
    13: ("Acta Sumerologica", "0387-8082", "https://reseau-mirabel.info/revue/13797/Acta-Sumerologica-ASJ"),
    7: ("Revue d’assyriologie et d’archéologie orientale", "0373-6032", "https://portal.issn.org/resource/ISSN/0373-6032"),
    84: ("Oriens Antiquus", "0030-5189", "https://research.dial.uclouvain.be/entities/journal/3a6e59ea-64df-4499-aa9b-c7b8ff0b035c"),
    19: ("Baghdader Mitteilungen", "", "https://publications.dainst.org/journals/BaM/about"),
    10: ("Zeitschrift für Assyriologie und Vorderasiatische Archäologie", "1613-1150", "https://portal.issn.org/resource/ISSN/1613-1150"),
    30: ("Aula Orientalis", "0212-5730", "https://www.ub.edu/ipoa/wp-content/uploads/2021/08/20122AuOr00Index.pdf#page=2"),
    21: ("Journal of Cuneiform Studies", "0022-0256", "https://www.journals.uchicago.edu/journal/jcs"),
    36: ("Orient", "0473-3851", "https://www.jstage.jst.go.jp/browse/orient/"),
    102: ("Recueil de travaux relatifs à la philologie et à l’archéologie égyptiennes et assyriennes", "1245-6403", "https://catalogue.bnf.fr/ark:/12148/cb32849332g"),
    283: ("ZINBUN", "0084-5515", "https://repository.kulib.kyoto-u.ac.jp/handle/2433/48269"),
    26: ("Nouvelles assyriologiques brèves et utilitaires", "0989-5671", "https://portal.issn.org/resource/ISSN/0989-5671"),
}

BNF.update({
    30383: ("cb307488058", "title, Lau, Columbia University Press and 1906"),
    220595: ("cb450931617", "collection title, 2014 and volume 1 in the contents"),
    1645537: ("cb39231298x", "title, series volume 3.2 and 1997"),
    1663095: ("cb32509130w", "title, excavations, Parrot and 1954"),
    137939: ("cb43830372k", "title, 2009, authors and publisher"),
    1648732: ("cb314675235", "title, Thureau-Dangin and 1903"),
    39028: ("cb36608731c", "title, Sollberger and 1966"),
    17696: ("cb322662127", "title, Harvard Semitic Series 4, Hussey and 1915"),
    26934: ("cb413620585", "title, British Museum inventory range and 1993"),
    27408: ("cb413620434", "title, British Museum inventory range and 1995"),
    153172: ("cb412724151", "first title, identification of authors and 2007"),
    1660500: ("cb38870846t", "title, Nies Babylonian Collection and 2001"),
    137799: ("cb41285057s", "title, British Museum inventory range and 2006"),
})

# ETANA Core Texts PDF identifier, printed part, number of preliminary pages.
CT = {
    15873: ("14471", "I", 3),
    15906: ("17058", "III", 3),
    15952: ("17057", "V", 3),
    15969: ("17060", "VII", 4),
    16045: ("17062", "IX", 4),
    16084: ("17063", "X", 4),
}


def ct_url(number):
    return "https://etana.org/sites/default/files/coretexts/" + CT[number][0] + ".pdf"

BNF.update({
    1747109: ("cb40146669j", "title, Altavilla and 2005"),
    1512708: ("cb422935300", "title, Englund and 1990"),
    43123: ("cb32486873v", "full title, Nies and 1920"),
    100007: ("cb413788806", "title, Sharlach and 2004"),
    13235: ("cb31114020g", "title, Pinches and 1915"),
    9059: ("cb35260066k", "title, Pettinato and 1969"),
    1649743: ("cb31593069x", "title, Virolleaud and 1903"),
    19883: ("cb425779545", "title, Michałowski and 1993"),
    54456: ("cb40148655b", "title, Nisaba 7 and 2005"),
    23176: ("cb37412886g", "title, Grégoire and 1981"),
    56942: ("cb352603412", "title, Grégoire and 1970"),
    42121: ("cb35246787h", "title, Limet and 1976"),
    34642: ("cb435525370", "title, SANTAG 7 and 2002"),
    220475: ("cb474805512", "title, Nisaba 34, three authors and 2023"),
    27024: ("cb41362071c", "title, Molina and 1993"),
    63638: ("cb34723185r", "title, Charpin and Durand, first part and 1981"),
    35297: ("cb38870902g", "title, Sigrist and 1991"),
    25571: ("cb41362117v", "title, Owen and 1991"),
    1515097: ("cb374391332", "title, Sallaberger and 1993"),
    20317: ("cb33080094m", "title, Limet and 1960"),
    42899: ("cb30848523j", "title, Lutz and 1928"),
    1653846: ("cb33864454d", "title, Oppenheim and 1948"),
    29986: ("cb34829694q", "title, Sauren and 1978"),
    1747083: ("cb451332754", "title, Tsouparopoulou and 2015"),
    154541: ("cb46868012v", "title, Maiocchi and Visicato, 2020"),
    1655745: ("cb31622385g", "title, Ward and 1910"),
    110895: ("cb41285149f", "title, Politi and Verderame, 2005"),
    131988: ("cb34686969h", "title, Durand and 1982"),
    231444: ("cb314675146", "title, Cros, Thureau-Dangin and 1910"),
    100317: ("cb422968687", "title, BPOA 6, part one and 2009"),
    11361: ("cb36677951r", "title, AUCT 2, Sigrist and 1988"),
    63694: ("cb32108583n", "title, Fish and 1932"),
    1648044: ("cb30645418m", "title, Janneau and 1911"),
    55442: ("cb420886736", "title, volume II, Sigrist and 2004"),
    10388: ("cb36677951r", "title, AUCT 1, Sigrist and 1984"),
    101321: ("cb422968687", "title, BPOA 7, part two and 2009"),
    111273: ("cb42088125z", "title, Owen and 2007"),
    11774: ("cb366779523", "title, AUCT 3, Sigrist and 1988"),
    52983: ("cb366447092", "title, Steinkeller and 1989"),
    1663057: ("cb366595882", "title, Steible and 1991"),
    8661: ("cb31325640j", "title, Schneider and 1932"),
})

BNF.update({
    1666251: ("cb31467509m", "title, Thureau-Dangin and 1907"),
    83446: ("cb46541251p", "title, Dahl and 2020"),
    19860: ("cb348162742", "title, Snell and 1982"),
    175916: ("cb32281986x", "title, Jean and 1923"),
    49050: ("cb32302946f", "title, Keiser and 1919"),
    1748639: ("cb352218050", "title, Sollberger and Kupper, 1971"),
    1771468: ("cb348889669", "title, supplement, Speleers and 1943"),
    12623: ("cb35005573v", "Birmingham City Museum catalogue, volume 1, Watson and 1986"),
    142864: ("cb35658690h", "title, Dalley and 1979"),
})

JOURNALS.update({
    110: ("Journal of Semitic Studies", "0022-4480", "https://academic.oup.com/jss"),
    278: ("Anatolia Antiqua", "1018-1946", "https://journals.openedition.org/anatoliaantiqua/"),
    286: JOURNALS[36],
    145: JOURNALS[13],
})

DOI = {
    1645537: "10.3138/9781442657069",
    100007: "10.1163/9789047412342",
    167287: "10.5356/orient1960.16.1",
    49508: "10.1515/zava.1959.53.1.51",
    1515097: "10.1515/9783110889253",
    1647904: "10.1163/9789004670426_004",
    1790617: "10.2307/jj.8784672.9",
    53932: "10.1163/9789004186569_012",
    19769: "10.1093/jss/1.3.206",
    52936: "10.3406/anata.1991.1145",
}

ARTICLE_LINKS = {
    1654421: ("https://www.jstor.org/stable/592306", "10.2307/592306", "jstor",
              "title, Lau, 1897, JAOS 18 and pages 363–365"),
    167287: ("https://www.jstage.jst.go.jp/article/orient1960/16/0/16_0_1/_article",
             "10.5356/orient1960.16.1", "jstage", "title, year, volume 16, pages 1–110 and Gomi"),
    1597708: ("https://www.jstage.jst.go.jp/article/orient1960/17/0/17_0_19/_article/-char/en",
              "10.5356/orient1960.17.19", "jstage", "title, year, volume 17, pages 19–48 and Gomi"),
    52936: ("https://www.persee.fr/doc/anata_1018-1946_1991_num_1_1_1145",
            "10.3406/anata.1991.1145", "persee", "title, volume 1, year and Lafont"),
    1647918: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00076639",
              "", "keibi", "title, part II and Maekawa"),
}

RLA_URL = "https://rla.badw.de/reallexikon/abkuerzungslisten/literatur-und-koerperschaften.html"
CINII = {
    23579: ("BA50980797", "Tohru Gomi", "MVN 12"),
    22257: ("BA27145711", "G. Pettinato; H. Waetzoldt; F. Pomponio", "MVN 7, part 2"),
    21834: ("BA27145711", "G. Pettinato; H. Waetzoldt; F. Pomponio", "MVN 6, part 1"),
    20625: ("BA69076309", "Herbert Sauren", "MVN 2"),
    23330: ("BA50979641", "David Owen", "MVN 11"),
    21545: ("BA27145846", "Edmond Sollberger", "MVN 5"),
    22961: ("BA50979018", "D. Snell", "MVN 9"),
    24089: ("BA63989750", "Marcel Sigrist; David I. Owen; Gordon D. Young", "MVN 13, part 2"),
    60124: ("BA63989750", "David I. Owen", "MVN 3, part 1"),
    21277: ("BA50976778", "L. Cagni; G. Pettinato", "MVN 4"),
    22709: ("BA50977828", "D. Calvot; G. Pettinato; S.A. Picchioni; F. Reshid", "MVN 8"),
    36935: ("BN0519964X", "Tohru Gomi; Susumu Sato", "1990, title and authors in Japanese"),
}

ARTICLE_LINKS.update({
    1643628: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00077120",
              "", "keibi", "full thesis title, year and Richard Carroll Nelson"),
    28140: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00123711",
            "", "keibi", "title and British Museum inventory range"),
})

BNF.update({
    19891: ("cb350928416", "title, Fales and 1989"),
    61395: ("cb321814940", "title, Gordon and 1952"),
    37704: ("cb36618308z", "title, Sigrist and Owen, 1983"),
    33991: ("cb304959447", "title, Genouillac and 1911"),
    41709: ("cb30777709r", "title, Legrain and 1912"),
    285: ("cb33864454d", "title, Oppenheim and 1948"),
    101224: ("cb31951236w", "title, Clay and 1915"),
    55947: ("cb43552531x", "title, series and 2000"),
    102380: ("cb31951232h", "title, Clay and 1923"),
    1669609: ("cb34798314f", "title, Rashid and 1983"),
    1671979: ("cb366595882", "title, FAOS 9/1, Steible and 1991"),
    1775481: ("cb46574357c", "title, MC 24 and 2019"),
    117519: ("cb45130335f", "title, Nisaba 30, Owen and 2016"),
})

JOURNALS.update({
    31: ("Manchester Cuneiform Studies", "", RLA_URL),
    114: ("Bulletin of the Ancient Orient Museum", "0388-7219", "https://ci.nii.ac.jp/ncid/AN00179738?l=en"),
    2: ("Archiv für Orientforschung", "0066-6440", "https://bibliothek.univie.ac.at/fb-afrikawissenschaften_orientalistik/files/zeitschriften_orientalistik.pdf#page=6"),
    51: ("Iraq", "0021-0889", "https://www.cambridge.org/core/journals/iraq"),
})

DOI.update({
    19672: "10.2307/3631775",
    226199: "10.1017/irq.2017.8",
    1649424: "10.1515/9781575068718-021",
    117385: "10.2307/1360039",
    51918: "10.2307/4200481",
    1753094: "10.5913/2013116.ch17",
    110471: "10.2307/jj.18654686.24",
    7687: "10.1086/369704",
    48925: "10.1515/zava.2001.91.1.85",
    48919: "10.1515/zava.93.1.53",
    56920: "10.1515/zava.2001.91.2.207",
    53217: "10.3138/9781442675551",
    1776129: "10.2307/4200280",
    1680115: "10.1524/aofo.1988.15.12.30",
    1639413: "10.1163/156852088x00070",
    1546108: "10.2307/1359571",
    1648102: "10.31826/9781463209209",
    53643: "10.2143/bior.64.3.2023945",
})

CINII.update({
    1641252: ("BB09522254?l=en", "Louis Speleers", "1925 and author"),
})

ARTICLE_LINKS.update({
    12396: ("https://aom-tokyo.sakura.ne.jp/publication/bulletin.html", "",
            "aom", "BAOM II, 1980, first page 13 and Gomi"),
    1597963: ("https://www.ori.uni-heidelberg.de/assyriologie/mitarbeiter/pettinato.html", "",
              "heidelberg", "Pettinato bibliography, 1974, OA 13, pp. 199–210"),
    1647794: ("https://www.ori.uni-heidelberg.de/assyriologie/mitarbeiter/pettinato.html", "",
              "heidelberg", "Pettinato bibliography, 1976, OA 15, pp. 141–144"),
    1645075: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00014594", "",
              "keibi", "title, Fischer, Baghdader Mitteilungen 28, pp. 97–183"),
    1652454: ("https://www.degruyterbrill.com/document/doi/10.1515/zava.1992.82.1.60/html",
              "10.1515/zava.1992.82.1.60", "degruyter", "title, Fischer, ZA 82, pp. 60–91"),
    1647805: ("https://www.jstor.org/stable/23301333", "", "jstor",
              "title and continuation in Revue d’assyriologie 57/4, 1963"),
    1645589: ("https://babylonian-collection.yale.edu/early-near-eastern-seals-yale-babylonian-collection",
              "", "yale", "title, Buchanan and 1981"),
    1785906: ("https://geuthner.com/pdf/Catalogue_Geuthner.pdf#page=31", "",
              "geuthner", "publisher catalogue, AAICAB, Les sources 3, 2003"),
    110387: ("https://www.nino-leiden.nl/publication/sumerian-archival-texts", "",
             "nino", "title, series TLB 3 and 1973"),
    117703: ("https://www.wook.pt/en/livro/tablets-from-the-princeton-theological-seminary-marcel-sigrist/23842073",
             "", "wook", "title, Ur III period part 2, Sigrist and 2005"),
    99: ("https://books.google.com/books?id=hPpKAQAAMAAJ", "",
         "google_books", "title, Louvre, publisher Hachette, Delaporte and 1920"),
    1664850: ("https://books.google.com/books/about/Fouilles_de_Telloh.html?id=7WbHiEE1risC",
              "", "google_books", "Fouilles de Telloh, Genouillac, Geuthner, 1936"),
})

KYOTO_YEARBOOK = "https://www.zinbun.kyoto-u.ac.jp/files/zinbun2004.pdf#page=199"
ELTE = "https://hebraisztika.hu/site/searchresult?callnumber=29."
ARTICLE_LINKS.update({
    1597649: ("https://cdn.vanderbilt.edu/vu-my/wp-content/uploads/sites/1671/2014/12/14130034/ois91.pdf#page=250",
              "", "bibliography", "Maeda, Haverford collation, ASJ 2, pp. 197–224"),
    9458: ("https://cdn.vanderbilt.edu/vu-my/wp-content/uploads/sites/1671/2014/12/14130034/ois91.pdf#page=248",
           "", "bibliography", "Gomi, part I, ASJ 2, pp. 1–36"),
    9575: ("https://oi.uchicago.edu/sites/default/files/uploads/shared/docs/saoc62.pdf#page=193",
           "", "bibliography", "Gomi, part II, ASJ 3, pp. 149–184"),
    34975: ("https://www.cambridge.org/core/books/abs/cambridge-ancient-history/bibliographies/EDF7D83F35182634AD14C49F37425EDC",
            "", "bibliography", "Jean, title, Revue d’assyriologie 19, 1922, first page 1"),
    35097: ("https://www.academia.edu/37076759/Garden_Administration_in_the_Girsu_Province_during_the_Neo_Sumerian_Period",
            "", "bibliography", "Lambert and Figulla, part II, RA 58, pp. 97–110"),
    1648110: (ELTE, "", "elte", "title, Lambert, RA 54, 1960"),
    1653127: ("https://unora.unior.it/handle/11574/39139", "", "unior",
              "title, Mander and 1998"),
    51936: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00011402", "", "keibi",
            "title, part I and Molina"),
    53931: ("https://unifind.unior.it/v1/dataservice/files/cv/f403db8e-06e2-4038-b4c7-20beaceb5a2e#page=1",
            "", "unior", "thesis title and author’s institutional CV"),
    1647814: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00013535", "", "keibi",
              "title, Maekawa and 1999"),
    10142: (KYOTO_YEARBOOK, "", "kyoto", "Maekawa, part X, ASJ 17"),
    10070: (KYOTO_YEARBOOK, "", "kyoto", "Maekawa, part VIII, ASJ 14, pp. 173–243"),
    10211: (KYOTO_YEARBOOK, "", "kyoto", "Maekawa, part XI, ASJ 19, pp. 113–145"),
    10102: (KYOTO_YEARBOOK, "", "kyoto", "Maekawa, part IX, ASJ 15, pp. 107–129"),
    95764: (KYOTO_YEARBOOK, "", "kyoto", "Maekawa, part XII, Zinbun 34, pp. 145–166"),
    9813: ("https://www.academia.edu/42054386/The_Agricultural_Texts_of_Ur_III_Lagash_of_the_British_Museum_V_",
           "", "bibliography", "title, part V, ASJ 9 and 1987"),
    9774: ("https://www.academia.edu/42053433/The_Agricultural_Texts_of_Ur_III_Lagash_of_the_British_Museum_III_",
           "", "bibliography", "title, part III and Maekawa"),
})

DOI.update({
    1649634: "10.1515/zava.1970.60.1.70",
    19190: "10.2307/592814",
    19630: "10.2307/1359665",
    1652550: "10.2307/1359636",
    1597755: "10.2307/1359674",
    54911: "10.1086/382555",
    1777279: "10.2307/1359684",
    86053: "10.1007/978-3-319-44597-7",
})

# These journal IDs also have verified article metadata in the corresponding
# Crossref DOI. A serial-level link opens the ISSN record, never another article.
CROSSREF_JOURNALS = {
    82: ("Journal of the Economic and Social History of the Orient", "0022-4995", 19672),
    117: ("The American Journal of Semitic Languages and Literatures", "1062-0516", 7687),
    33: ("Altorientalische Forschungen", "0232-8461", 1680115),
    20: ("Bibliotheca Orientalis", "0006-1913", 53643),
    40: ("Journal of the American Oriental Society", "0003-0279", 19190),
    29: ("Journal of Near Eastern Studies", "0022-2968", 54911),
}
for journal_id, (title, issn, publication_id) in CROSSREF_JOURNALS.items():
    JOURNALS[journal_id] = (title, issn, "https://portal.issn.org/resource/ISSN/" + issn)

DOI.update({
    14302: "10.7227/bjrl.64.1.5",
    1648071: "10.2307/jj.18654661.27",
    1657794: "10.1163/9789004664951_035",
    17893: "10.2307/4200108",
})

DOI.update({
    19323: "10.2307/1359155",
    1776318: "10.3917/assy.115.0033",
    48888: "10.1163/9789047408239_025",
    52934: "10.1515/zava.2000.90.2.161",
    1666251: "10.1515/9783112790731",
    53709: "10.1086/703851",
})

JOURNALS[102] = ("Recueil de travaux relatifs à la philologie et à l’archéologie égyptiennes et assyriennes",
                 "1245-6403", "https://catalogue.bnf.fr/ark:/12148/cb32849332g")

CINII[1660071] = ("BB09382734", "R. C. McNeil", "1970 dissertation, University of Pennsylvania")
ARTICLE_LINKS.update({
    9786: ("https://arpi.unipi.it/retrieve/b25a807e-27a6-49f0-85f2-bfb5023f4b68/The%20Natural%20Environment%20of%20Southern%20Mesopotamia%20Animals%20Plants%20and%20Landscape%20in%20Cuneiform%20Texts.pdf#page=22",
           "", "bibliography", "Snell, title, ASJ 8, pp. 133–217"),
    1645084: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00022476", "", "keibi",
              "title and Fischer, Baghdader Mitteilungen 27"),
    35195: ("https://www.jstor.org/stable/23282258", "", "jstor",
            "Durand, title, RA 73, pp. 23–35"),
    12762: (RLA_URL, "", "rla", "BCT 2, title, Watson and 1993"),
    10195: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00022820", "", "keibi",
            "title, Maekawa and 1996"),
    30694: (RLA_URL, "", "rla", "title, Buccellati and 1966"),
    110863: ("https://vergil.uni-tuebingen.de/keibi/Record/KEI00067713", "", "keibi",
             "title, part I, ASJ 3, pp. 37–61"),
    10057: ("https://ocb.uni-tuebingen.de/Record/KEI00044453", "", "keibi",
            "title, part VII, ASJ 13, pp. 195–235"),
    1649494: (ELTE, "", "elte", "title, Lambert, RA 55, 1961, bibliographic record only"),
})

DOI.update({
    9115: "10.1524/aofo.1980.7.jg.269",
    1645526: "10.2307/504711",
    1647818: "10.1086/684975",
    1648150: "10.1086/369671",
    1648460: "10.1086/372223",
    1649398: "10.1524/aofo.1996.23.2.254",
    1649636: "10.1524/aofo.1979.6.jg.15",
    19204: "10.2307/592928",
    19283: "10.2307/1359505",
    19465: "10.2307/1359885",
    19487: "10.2307/1359753",
    19740: "10.1017/s0035869x00078928",
    19673: "10.1163/156852081x00068",
    52903: "10.2307/1359937",
    1650919: "10.1515/za-1993-0104",
    19399: "10.2307/1359760",
})

JOURNALS[133] = ("Hungarian Assyriological Review", "2732-2610", "https://harjournal.com/about-us/")
ARTICLE_LINKS[1790688] = (
    "https://harjournal.com/article/har01a01/", "10.52093/hara-202001-00001-000",
    "har", "title, Zólyomi, volume 1, issue 1, pp. 9–19 and 2020"
)

DOI.update({
    1656072: "10.2307/1359706",
    19727: "10.1086/373514",
})

# Distinguish Leemans's article from the different item linked by the CDLI field.
DOI[19330] = "10.2307/3515937"

DOI.update({
    163: "10.1524/aofo.1997.24.1.35",
    1657741: "10.1524/aofo.1989.16.12.42",
})

DOI[1659705] = "10.1524/aofo.1988.15.12.231"

# ITT II/1, pp. 5–58, first printed entry on each successive catalogue page.
# Pages 37–38 continue no. 892 and introduce no further numbers.
ITT_II_FIRST = (
    (617, 14), (619, 15), (624, 16), (630, 17), (634, 18), (641, 19),
    (652, 20), (667, 21), (685, 22), (695, 23), (705, 24), (720, 25),
    (728, 26), (732, 27), (734, 28), (739, 29), (745, 30), (750, 31),
    (756, 32), (761, 33), (767, 34), (777, 35), (790, 36), (797, 37),
    (811, 38), (825, 39), (836, 40), (845, 41), (856, 42), (865, 43),
    (875, 44), (883, 45), (893, 48), (896, 49), (903, 50), (905, 51),
    (910, 52), (915, 53), (921, 54), (925, 55), (927, 56), (934, 57),
    (940, 58), (947, 59), (952, 60), (961, 61), (968, 62), (979, 63),
    (993, 64), (1000, 65), (1011, 66), (1030, 67),
)

DOI.update({
    1652051: "10.1163/9789004497214_006",
    49533: "10.1515/zava.1959.53.1.93",
    138845: "10.21825/akkadica.100206",
    1660931: "10.1515/za.2006.006",
    1777517: "10.1017/s0035869x00112067",
    1650159: "10.1086/jcs25608618",
    117519: "10.1515/9781575063935",
})
JOURNALS.update({
    25: ("Akkadica", "0772-1331",
         "https://reseau-mirabel.info/revue/11702/Akkadica-revue-semestrielle-de-la-Fondation-assyriologique-Georges-Dossin"),
    62: ("Journal of the Royal Asiatic Society of Great Britain & Ireland", "0035-869X",
         "https://portal.issn.org/resource/issn/0035-869X"),
})

DOI.update({
    117709: "10.3917/assy.098.0001",
    177038: "10.5615/jcunestud.63.0035",
})

DOI[208261] = "10.2307/jj.18654686.15"

DOI.update({
    1768956: "10.1086/684811",
    224464: "10.1515/9781501503696-007",
})
