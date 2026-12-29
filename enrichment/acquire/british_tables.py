"""Printed readings checked against the images of the ETANA scans."""

# CBT II, foreword pp. ix–x. Preserve the printed ranges, including the
# letter suffixes on the upper boundaries. Party names are as printed.
BATCHES = """
9|96-4-8|426-469|15231-15274|A. Orage
9|96-4-10|1-507|15275-15780|Thoma Hindi
9|96-6-12|1-592|15780a-16372|Messrs Livingstone, Muir & Co
9|96-6-13|1-92|16373-16464|K. Minassian
9|92-5-16|1-420|16465-16884|Messrs Selim Homsy & Co
9|92-7-9|1-402|16885-17286|Messrs Selim Homsy & Co
9|94-1-15|1-310c|17287-17596c|Messrs Selim Homsy & Co
9|94-10-13|1-144|17597-17740|Messrs Selim Homsy & Co
9|94-10-15|1-297|17741-18037|Malcolm Thaddeus, Baghdad
9|94-10-16|1-175a|18038-18212a|W. T. Burbush, Birmingham
9|94-10-17|1-38|18213-18250|A. Minassian, Constantinople
9|94-10-18|1-33|18251-18283|Mihran Sivadjian, Paris
9|94-12-22|1-59|18284-18342|Messrs J. C. P. Hotz & Son
9|95-3-29|1-490|18343-18832|Messrs Selim Homsy & Co
9|95-3-30|1-100|18833-18932|Messrs Selim Homsy & Co
9|95-4-8|1-22|18933-18954|K. Minassian, Constantinople
9|95-5-13|1-20|18955-18974|Messrs F. Huth & Co
9|95-5-15|1-48|18975-19022|A. Goll, Zurich
9|95-10-12|1-330a|19023-19352a|D. Thoma and F. S. Antoine, Baghdad
9|95-10-14|1-177a|19353-19529a|C. Pinches
9|95-10-15|1-188|19530-19717|Messrs Bowyer & Bartleet
9|95-10-16|1-243a|19718-19960a|W. I. Burbush
9|95-10-17|1-1050a|19961-21010a|Messrs F. C. Strick & Co
9|95-10-18|1-115|21011-21125|K. Minassian
9|95-10-19|1-86|21126-21211|Messrs Petros & Izaiez
9|95-11-9|1-14|21212-21225|R. F. Sayegh, Basrah
9|95-11-11|1-16|21226-21241|Y. Svoboda, Baghdad
9|95-11-12|1-93a|21242-21334a|H. N. Mashal, Manchester
9|96-3-30|1-555a|21335-21889a|Messrs Homsy
9|96-4-4|1-6|21890-21895|Messrs Bowyer & Co
9|96-4-9|1-542|21896-22444|Daud Thoma
9|96-6-15|1|22445|Captain H. V. Cowley, Baghdad
9|96-4-1|1-5|22446-22450|Messrs F. Huth & Co
9|94-1-15|311-516g|22509-22714g|Messrs Selim Homsy & Co
9|97-3-15|1-23|22715-22737|Messrs Mann & Bishop
9|97-5-10|1-117|22738-22854|J. Svoboda
9|97-5-11|1-110|22855-22964|Messrs Rollin & Feuardent
9|97-5-12|1-138a|22965-23102a|A. Rassam
9|97-5-13|1-184|23103-23286|Elias Gejou, Baghdad
9|97-5-14|1-36|23287-23322|Captain H. V. Cowley, Baghdad
9|97-5-15|1-214|23323-23536|Thoma Hindi and Asher Salem
9|97-5-16|1-43|23537-23579|Charles Pinches
9|98-2-12|1|23580|Captain H. V. Cowley, Baghdad
9|98-2-14|1-38|23581-23618|A. Rassam
10|94-10-19|1-54|12230-12283|Messrs Lynch Bros of London
10|94-10-20|1|12284|Messrs Habra Bros
10|94-10-22|1-3|12285-12287|A. Holland
10|94-12-24|1-101|12288-12388|Charles Pinches
10|95-12-14|1-420|12389-12808|Mr Essayie of Paris
10|96-3-26|1-101|12809-12909|Alfred Holland, Baghdad
10|96-3-28|1-736|12910-13645|J. H. Binney, Baghdad
10|96-3-31|1-255|13646-13900|Messrs F. Huth & Co
10|96-4-2|1-402|13901-14302|C. Pinches, London, agent for Mr Faraye of Baghdad
10|96-4-6|1-309|14303-14611|Malcolm Thaddeus
10|96-4-7|1-194|14612-14805|Captain H. V. Cowley
10|96-4-8|1-425|14806-15230|A. Orage
"""

# CBT I headings obscured by OCR, or split over two entries. Number,
# PDF page, bracketed registration, height and width in inches, counts.
FIRST = """
12360|24|95-12-24, 73|1 1/2|1 1/2|4 5
12429|30|95-12-14, 41|2 3/8|2 1/8|9 9 2
12431|30|95-12-14, 43|2 9/16|1 11/16|8 6
12428A|30|95-12-14, 40a|1 1/2|2 7/16|9 9 5
12428B|30|95-12-14, 40b|2 1/2|1 7/16|14 15
12439A|31|95-12-14, 51a|1 5/8|1 3/4|6 5
12439B|31|95-12-14, 51b|1 9/16|1 7/16|7 8
12588A|45|95-12-14, 200a|1 7/8|1 1/4|9
12630A|49|95-12-14, 242a|1 1/2|1 1/2|4
12630B|49|95-12-14, 242b|1 1/2|1 7/16|6
12636A|49|95-12-14, 248a|1 1/2|1 15/16|8 8
12636B|49|95-12-14, 248b|3/4|1 5/16|5 7
12650A|51|95-12-14, 262a|1 3/4|1 1/4|11 9
12650B|51|95-12-14, 262b|2 13/16|2 5/16|8 12
12704A|55|95-12-14, 316a|1/2|1 1/4|3 3
12704B|55|95-12-14, 316b|1 3/16|11/16|7 8
12738A|58|95-12-14, 350a|7/8|1|3 3 1
12738B|58|95-12-14, 350b|1|13/16|3 3
13000A|81|96-3-28, 91a|2|1 1/2|6
13461|126|96-3-28, 552|1 1/4|1 1/8|5 7
13553|134|98-3-28, 644|1 11/16|15/16|5 6
13729|149|96-3-31, 84|1 7/8|1 11/16|5 3
13730|149|96-3-31, 85|2 7/8|1 13/16|11 11
13767|152|96-3-31, 122|1 3/4|1 1/2|5 4
14045|176|96-4-2, 146|2 1/8|1 5/8|7 8
14302|197|96-4-2, 403|1 1/4|1 1/8|
14498|214|96-4-6, 196|1 7/16|1 3/16|8 5
15030|266|96-4-8, 225|1 9/16|1 5/16|
15130|275|96-4-8, 325|1 1/2|1 1/16|9 10
"""

# CBT II. The printed number and registration are independent readings.
# The odd header on page 215 and unsuffixed sequences remain as printed.
SECOND = """
18023|110|94-10-15, 283
19010|142|95-5-15, 36
19128|146|95-10-12, 106
19129|146|95-10-12, 107
19130|146|95-10-12, 108
19511a|158|95-10-14, 159a
19960a|171|95-10-16, 243
20871a|198|95-10-17, 911a
20956|202|95-10-17, 996
20970a|203|95-10-17, 1010a
20971a|203|95-10-17, 1011a
21110a|208|95-10-18, 100a
21335|215|96-6-30, 1
21336|215|96-6-30, 2
21337|215|96-6-30, 3
21592|223|96-3-30, 258
22374|245|96-4-9, 479
23027|267|97-5-12, 27
23028|267|97-5-12, 28
23065a|269|97-5-12, 101a
23071a|269|97-5-12, 107a
23074a|269|97-5-12, 110a
23075a|269|97-5-12, 111a
23175a|273|97-5-13, 73
"""

# Physical observations on the same inspected pages.
CASES = {
    "13000a": "case of numbered tablet",
    "19511a": "case unopened",
    "20871a": "case unopened",
    "20970a": "case unopened",
    "20971a": "case unopened",
    "21110a": "case unopened",
    "23065a": "tablet in case",
    "23071a": "case unopened",
    "23074a": "case unopened",
    "23075a": "case unopened",
}
LABELS = {"18023": "messenger text", "19130": "messenger text", "23028": "caravan text"}
SEAL_MENTIONS = {"12360", "13000a", "13729", "15030", "19960a", *CASES}
