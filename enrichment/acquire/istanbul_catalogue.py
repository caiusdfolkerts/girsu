"""Observations from H. de Genouillac, ITT II/1 (1910), Paris, Leroux.

This table keys historical readings to the printed inventory. It makes no
assertion about the identification of the individual objects today. See
istanbul.md for citations, scan keys, collation, limits and usage.

Columns in ITEMS
    printed pages, item, dimensions, features, optional subject gloss.
    Measurements in mm except where 'cm' is explicit. First number is
    height unless prefixed (d diameter, G greatest diameter, g greatest
    dimension, w width, t cross-section height, u unlabeled). The second
    number is not necessarily labelled as width. See the parser for keys.
    Features are case-sensitive. Digits count columns as reported or
    preserved. Silence in the source is not evidence of absence.
"""

from .istanbul_topics import add_subjects


ITEMS = """\
5 617 123 CS grain wages for 46 workers
5-6 618 168x140 3 barley and wool for women and their children
6 619 u165x165 4 annual expenses of a textile workshop
6 620 u177x155 4 shorn and unshorn sheep, lambs and kids
6 621 108 2 wages of harvest workers
6 622 129 2 wool garments issued from the palace over ten years
6-7 623 115 2 sheep and shepherds
7 624 136 2 temple and palace officials
7 625 120 2 wages in food
7 626 - L
7 627 130 2 payment for hired ox drivers
7 628 120 - baskets of wool for garments
7-8 629 138 2 annual grain expenditure
8 630 134 2 monthly provisions and offerings
8 631 91x86 F2 reed bundles and other supplies
8 632 140 2 small livestock and shepherds
8 633 140 F2 harvest on temple fields
9 634 110 2 personal grain and flour accounts
9 635 47 CSPW barley for a mill
9 636 49 CSP barley delivery
9 637 63 - monthly payments to hired ox drivers
9 638 68 - travel provisions including for Elamites
9 639 62 - travel provisions for people and donkey teams
9-10 640 61 - travel provisions including for Elamites
10 641 50 - travel provisions including for the governor of Sabum
10 642 41 - work on a field channel
10 643 50 - travel provisions including for journeys to and from Susa
10 644 54 - travel provisions
10 645 49 - travel provisions including for journeys to Adamdun
10 646 41 - sale of copper objects
10 647 38 SP pitch for the grand vizier
10 648 39 - travel provisions
10 649 43 - wages over twelve days
10 650 38 - travel provisions including for a king's son
10-11 651 43 T basket label for records of barley and wool payments
11 652 40 - barley for sowing and payment
11 653 45 - travel provisions including for a journey to Susa
11 654 36 - barley for a temple mill
11 655 37 - barley delivery
11 656 50 - travel provisions
11 657 - D
11 658 35 - barley delivery for shepherds
11 659 - D
11 660 34 - travel provisions
11 661 35 - barley wages for weavers
11 662 - D
11 663 45 - delivery of dates and cucumbers
11 664 42 - barley and drink for workers
11 665 49 - travel provisions including for journeys to and from Susa
11-12 666 47 - travel provisions including for Elamites
12 667 48 - travel provisions including for journeys to Susa
12 668 50 - travel provisions
12 669 - D
12 670 - D
12 671 - D
12 672 36 - sheep offerings by priests
12 673 34 - partial repayment of barley debt
12 674 34 - travel provisions including for Elamites
12 675 31 - travel provisions
12 676 - D
12 677 31 - travel provisions including for the governor of Adamdun
12 678 - D
12 679 44 - travel provisions
12 680 29 - travel provisions
12 681 - D
12 682 41 - travel provisions
12 683 45 - travel provisions including for Elamites
12-13 684 46 - travel provisions including for journeys to and from Susa
13 685 36 - digging and clearing land
13 686 80 - list of dead and absent personnel
13 687 44 - barley deliveries
13 688 55 - hiring contract
13 689 40 - offering of sheep
13 690 35 - barley delivery
13 691 42 - four weighed objects
13 692 40 - barley for reeds and gifts
13 693 38 - barley delivery
13 694 44 - possible list of implements
14 695 49 T basket label for records of festival offerings
14 696 45 - garment weight
14 697 39 - travel provisions including for palace personnel
14 698 48 - wool by weight
14 699 35 - travel provisions
14 700 45 C interest-bearing loan
14 701 50 CSP fish delivery
14 702 40 - wool garments as wages for weavers
14 703 39 - weights of garments
14 704 - TB
15 705 33 - barley delivery
15 706 - D
15 707 u20x30 O year name
15 708 32 - travel provisions
15 709 48 K hire of 26 oxen for a day
15 710 44 KS flour delivery
15 711 43 - hire of five donkeys
15 712 34 - barley for food
15 713 37 T basket label for payment accounts
15 714 43 - travel provisions
15 715 37 - travel provisions
15 716 - D
15 717 38 - barley as food for personnel
15 718 38 - travel provisions for Elamites
15 719 30 - travel provisions
16 720 172 4 expenditure of small livestock
16 721 120 2 list of personnel
16 722 164 2 payment list of 31 textile workers
16 723 215x215 7 field accounts
16 724 41 - sheep offering to Dumuzi
16 725 w28cm R large livestock and pack animals
16 726 165x135 3 harvest account
16-17 727 162x167 5 daily barley for oxen and sheep
17 728 16x16cm 5 list of hired personnel
17 729 120 2 wool by weight from sheep of the Girsu palace
17 730 156 2 sheep and shepherds
17-18 731 155 V3 daily shares for the household of the priests of Nina
18 732 20x19.5cm 6 payments and signatories
18-19 733 140 - judgment concerning a garment and an enslaved woman
19 734 180x185 5 food, wool, timber and vessel supplies
19 735 - L
19 736 170x128 4 wages of fishers and fowlers
19 737 167 3 annual barley deliveries for animal feed
19 738 - R temples
20 739 - L
20 740 187x197 5 large livestock
20 741 150x165 X5 sheepfolds and owners
20 742 105 2 payments for harvest work
20 743 d50 N hire of sheep and kids
20-21 744 93 - judgment possibly involving paternity and slavery
21 745 72 - dismissed or deceased workers
21 746 86 - judgment over the sale of an enslaved person
21 747 59 - hides of dead sheep
21 748 - - judgment concerning an enslaved family
21-22 749 41 CSP interest-bearing loan of fish
22 750 46 - fish for food
22 751 - - judgment involving the sale of a woman
22 752 84 - judgments involving slavery and manumission
22 753 55 - shearing of sheep
22 754 71 - persons receiving or bringing possible silver payments
22-23 755 42 S bitumen for construction and boat caulking
23 756 54 - travel provisions including for a king's son
23 757 48 CSP barley for boatmen
23 758 70 - list including dead personnel
23 759 - - judgment on repudiation and silver
23 760 46 - order concerning oil, flour and an orchard
24 761 38 - offerings of drink and flour
24 762 45 - numbers of female servants by year
24 763 46 SP barley payment for people from Adamdun
24 764 49 C interest-bearing barley loan
24 765 50 CSP barley payment
24-25 766 52 SP wages of women working on canals and a reservoir
25 767 35 - barley delivery
25 768 38 - reeds for wool baskets
25 769 49 - fish delivery
25 770 44 - quantity of barley
25 771 d54 N sheep account
25 772 44 - travel provisions including for journeys to and from Susa
25 773 38 - travel provisions for the governor of Sabum
25 774 38 - barley for food
25 775 40 - barley for food
25 776 45 - barley delivery by the governor of Girsu
26 777 43 - twelve new garments
26 778 50 - travel provisions
26 779 43 - travel provisions including for Elamites
26 780 - D
26 781 50 CS delivery of dates
26 782 46 CSP barley for workers
26 783 42 - wool baskets and other supplies
26 784 - D
26 785 34 - advance of fish at interest
26 786 34 - travel provisions for royal messengers
26 787 36 T basket label for large tablets
26 788 40 - four copper implements
26 789 38 - interest payment
27 790 190x152 F5 wages for women and men including weavers and gardeners
27 791 35 - offerings to Dunpae and Gudea
27 792 50 CSP barley for palace personnel
27 793 40 - offerings of fig cakes
27 794 35 - barley for offerings and weavers' wages
27 795 35 - bitumen and work at a statue site
27 796 58 - offerings possibly associated with a royal funeral
28 797 - D
28 798 w210 7 wool by weight over several years
28 799 41 - barley as payment for work
28 800 48 S food delivery including honey and cheese
28 801 49 - travel provisions
28 802 d58 N sheep belonging to workers and others
28 803 34 - travel provisions including for Elamites
28 804 40 - offerings at the new moon and on the fifteenth day
28 805 38 - judgment concerning a vow
28 806 40 - wages for thirty workers over thirty-two days
28 807 30 - animal hides
28 808 30 - sheep offerings
28 809 37 - travel provisions including for Elamites
28-29 810 45 T basket label for judgments
29 811 34 - barley payment for garden workers
29 812 50 - travel provisions including for fortress personnel
29 813 44 - one day of digging and weeding by 73 workers
29 814 - M
29 815 32 - sheep for a return journey from Anshan
29 816 - M
29 817 29 - receipt for dead sheep delivered to weavers
29 818 - D
29 819 30 - temple offerings
29 820 34 - travel provisions
29 821 36 - travel provisions
29 822 38 - offerings including drink and flour
29 823 39 - barley delivery
29-30 824 165x175 F6 temple accounts for food and payments
30 825 g29 YF barley provisions
30 826 35 - provisions
30 827 54 - travel provisions
30 828 30 - travel provisions
30 829 28 - offerings of oil and dates
30 830 65 - judgment on the sale of a daughter by her father
30 831 35 - hire of cattle and sheep
30 832 68 - judgment over the sale of a woman
30 833 70 - offerings
30 834 d85 NU writing exercise
30-31 835 40 S bread delivery
31 836 G49 KSP name and date on a bulla
31 837 G42 KSP provisions of drink and bread for Girsu couriers
31 838 G51 KS drink, flour and oil for Girsu couriers
31 839 G53 KS drink, flour and oil for couriers
31 840 - KS drink, flour and oil for Tigabba couriers
31 841 G51 KSA drink, flour and oil for Girsu couriers
31 842 G40 KSA drink, flour and oil for Girsu couriers
31 843 G47 KS drink, flour and oil for Girsu couriers
31-32 844 45 - wool by weight and wages for the weavers of Gimil-Sin
32 845 47 - barley for temple personnel
32 846 88 - sesame account
32 847 75 - entries concerning priests and fields
32 848 48 - wool for weavers and spinners
32 849 42 - fish as payment for work
32 850 d70 N sheep account with owners' names
32 851 64 - five days of work by men and women on waterways
32 852 d68 N2 small livestock
32 853 d80 N school model repeating three words on both faces
32 854 - M
32-33 855 93 2 list of 52 people receiving garments
33 856 105 V2 account of ox drivers and other personnel
33 857 75 S barley payments to domestic personnel
33 858 G51 KS drink, flour and oil as travel provisions
33 859 34 - barley wages
33 860 57 CSP barley delivery
33 861 50 CSP barley for temple personnel
33 862 g40 Y dated bulla
33 863 d46 YSP dated bulla
33 864 G40 YS travel provisions
34 865 62 - temple personnel
34 866 54 SA seal of the grand vizier
34 867 180x222 F6 large livestock
34 868 37 - travel provisions including for a minister
34 869 36 - equipment for couriers' chariots
34 870 - D
34 871 215x215 6 large livestock and pack animals
34 872 230x250 8 daily barley deliveries for oxen and sheep
34 873 190x195x55 6 sheepfolds and wool by weight
34 874 - M
35 875 220x230 7 monthly courier provisions, animal feed and offerings
35 876 240x164 F4 shorn and unshorn small livestock
35 877 255x190 F7 donkeys and plough oxen by temple
35 878 190 F5 butter, cheese and goat hair
35 879 230x180 I6 wool by weight
35 880 31 - travel provisions
35 881 37 - barley for food and payments
35 882 35 - wages for thirty days of work on boats
36 883 35 - silver delivery
36 884 31 - dead sheep
36 885 38 - fulling and weights of garments
36 886 34 - barley for masons
36 887 37 - barley for personnel
36 888 42 - food for the boys tending oxen
36 889 35 - cakes for offerings
36 890 180 5 harvest on leased fields
36 891 - M
36-39 892 180x185 5 possible temple or palace inventory of provisions and equipment
39 893 200x223 F8 flour expenditure including for Elamites
39 894 - L
39 895 215x200 6 agricultural accounts of several temples
40 896 178 V4 wages for transporting wood
40 897 184x182 5 small livestock belonging to palace and temples
40 898 - M
40 899 176x125 J4 small livestock
40 900 - M
40 901 98x120 F3 harvest by area and cultivator
40-41 902 123x102 2 garments grouped under three headings
41 903 119 FX3 sheepfold accounts with shepherds' names
41-42 904 149 - weavers and others receiving barley and cloth or wool
42 905 157x136 5 small livestock
42 906 w145 F harvest on temple fields
42 907 67 CSP temple personnel
42 908 80 - list of recipients
42-43 909 120 2 textiles and equipment at a Girsu weaving workshop
43 910 163 F4 grain harvest by field and cultivator
43 911 116 SA list of rug-ga
43 912 105 2 payment list of 39 recipients
43 913 107 - weavers' wages at Tigabba
43-44 914 105 - personnel by function and work assignment
44 915 103 - flour and grain for women's work
44 916 93 - boats and cargoes
44 917 89 2 persons receiving wool and cloth
44 918 70 - payments to thirteen women and their twelve children
44 919 103 - sheep, lambs and their keepers
44-45 920 94 - judgment on ownership of a house
45 921 83 - workdays of female servants
45 922 107 - boats and cargoes
45 923 90 - judgments involving slavery, theft and repudiation
45-46 924 120 - judgments relating to fields and obligations
46 925 90 - judgment on a woman's claim to freedom
46 926 93 - agricultural account
47 927 89 - boat account
47 928 88 - judgment concerning women and children in slavery
47 929 76 - judgment over the purchase of palm trees
47 930 - - list of names
47 931 96 - judgment involving marriage and childbirth
47 932 84 - judgment over the transfer of a female servant
47-48 933 88 - list of names
48 934 71 - grain payment for hired personnel
48 935 84 - deliveries by weight
48 936 94 - judgments concerning alleged barley theft and filiation
48 937 75 EFS barley, wool and oil as a royal gift
48 938 75 - oxen and list of names
48-49 939 79 - provisions including for a king's son
49 940 50 CSP barley for a mill
49 941 147 - debts paid in full or in part
49 942 43 CS barley delivery
49 943 55 CSA barley delivery
49 944 62 C donkeys, land clearance and payment in silver
49 945 50 CS probable barley delivery
49-50 946 49 CSP barley delivery
50 947 48 CSP barley for a mill
50 948 61 - judgment involving repudiation
50 949 79 - workers including porters and boat haulers
50 950 130 2HSP workers assigned to boats
50-51 951 56 ESP copper implements by weight
51 952 49 EFSP barley for poultry
51 953 43 QS probable barley delivery
51 954 43 EFS royal seal legend
51 955 35 - offerings including drink, flour and oil
51 956 - D
51 957 40 - offerings of drink and flour
51 958 - M
51 959 35 - offerings including drink, flour and oil
51-52 960 86 - judgment over a betrothal
52 961 88 - annual account of calves
52 962 83 - artisans and materials
52 963 98 - judgments concerning a female servant, theft and a cow
52 964 45 - offerings of drink and flour
52 965 - D
52 966 50 - travel provisions
52 967 38 - offerings of drink and flour
53 968 42 - barley delivery
53 969 47 - personal names
53 970 68 - work assignments of 170 people
53 971 45 - travel provisions
53 972 g37 YF barley provisions
53 973 37 - offerings at the new moon and on the fifteenth day
53 974 41 - sale of garments weighed after fulling
53 975 - D
53 976 68 ZSP receipt with a royal seal legend
53 977 50 KFSPA seals of two scribes
53 978 39 EFSA scribe's seal
54 979 45 SP barley delivery
54 980 47 SA barley delivery to a boatman
54 981 42 S barley for boatmen
54 982 37 - delivery of broken copper implements
54 983 20x29 - short note giving a name
54 984 44 ES barley delivery
54 985 43 - offerings at the new moon and on the fifteenth day
54 986 27 - offerings of oil and dates
54 987 38 S bread delivery
54 988 172 a5 large livestock and pack animals
54 989 27 - gift of oil
54 990 d40 YS dated bulla with a scribe's seal
54 991 d48 KSP provisions of drink, bread, flour and oil
54-55 992 t43 bSW drink, flour, oil and milk
55 993 d50 YS drink, bread and oil for Tigabba couriers
55 994 t40 bS food and drink expenditure
55 995 d46 KS drink, flour and oil for Girsu couriers
55 996 d43 KS oil and dates over twelve months
55 997 d45 KS drink, flour and oil
55 998 G75 YSP seal impressions and a reed impression
55 999 g57 YSP seal impression of a scribe
56 1000 - D
56 1001 - M
56 1002 G50 KS drink, flour and oil for Kinunir couriers
56 1003 30 - sheep hire
56 1004 35 - hire of a female donkey
56 1005 46 - temples in a raw wool account
56 1006 46 - fruit and cucumbers
56 1007 83 - transport boats by cargo or owner
56 1008 81 - judgment involving donkeys and foals
56 1009 - M
56-57 1010 85x74 F2 reversal of a judgment by the governor
57 1011 - M
57 1012 100x88 F2 wool for garments by weight
57 1013 83x97 F2 garment account
57 1014 - M
57 1015 - D
57 1016 35 - barley for flour
57 1017 - D
57 1018 - M
57 1019 41 - offerings of drink and flour
57 1020 42 - provisions and offerings
57 1021 100x97 F3 drink, flour and oil for offerings, travel and payments
57 1022 170x140 F5 payments, offerings and feed for geese
57 1023 24 I offerings of oil and dates
57 1024 29 - travel provisions
57 1025 31 - travel provisions
57 1026 - M
57 1027 - M
57 1028 - M
57 1029 - M
58 1030 75 2 sheep sent to and from Sabum
58 1031 - M
58 1032 - M
58 1033 - M
58 1034 - M
58 1035 - D
58 1036 d90x150 c6 vineyard valuation
58 1037 d73x100 c7 list principally of fishers
58 1038 54x56 - field plan with dimensions and price
"""

# Seal legend index on pp. 59–61. One row per index entry, in print order.
# Page and inventory or inventories | headword | father where legible |
# selected motifs. Superscript divine determinative written {d}, lacunae
# reduced to …, no normalization to modern name forms. The index sometimes
# assigns different names or more definite imagery than the main entry.
LEGENDS = """\
59 755|A-a-ba-…||
59 981|A-a-kal-la|Ur-{d}Nu-muš-da|
59 857|Á-zi-da|Šes-šes|
59 994|Arad-{d}Nannar||king holding a small vessel
59 866|Arad-{d}Nannar||
59 937|Arad-{d}Nannar||
59 951,977|Ba-zi|Šes-šes|presentation, eagle
59 984|{d}Babbar-a|Ur-{d}…|adoration
59 947|Dú(g)-ga-zi-da|Nig-ú-ru(m)|presentation
59 940|Dú(g)-ga-zi-da|Nig-ú-ru(m)|presentation, eagle
59 950|Íl-ku-ša and Da-da (his son)||presentation, crescent, vessel
59 800|Im-ti-dam||
59 976|Iš-ku-un-é-a|Kur-bi-la-…|presentation, king with handled vessel
59 763|Ku-ru-ub-{d}Šamaš and {d}Dun-gi-ba-ni (his son)||presentation, goddess, star, crescent
59 864|Lù-{d}Ba-ú|{d}Babbar-bar-ra|
59 998|Lù-dingir-ra|Ur-giš-ginar|Gilgameš and Ea-bani
59 911,943|Lù-{d}Dumu-zi|Ma-ni|adoration, seated god with staff, winged creature
59 942|Lù-{d}Gál-alim|Gù-de-a|
59 980|Lù-gi-na|Lù-{d}Ninni|adoration
59 838,841,842,843|Lù-kal-la|Ur-{d}Nina|
59 709|Lù-{d}Nin-dar-a|Lù-{d}Babbar|
59 977|Lù-{d}Nin-gir-su|Arad-mu|adoration
59 990|Lù-{d}Nin-gir-su|Ba-zi|
60 987|Lù-{d}Nin-gir-su|Ur-{d}Nina|crayfish, eagle
60 860|Lù-{d}Nin-šah|A-tu(d)|presentation, eagle
60 710|Lù-{d}Nin-šah|Ur-{d}Nin-gir-su|
60 792|Lù-pal-šà(g)-ga|Ur-{d}…|presentation
60 839,840,858|Lù-…||heroes fighting wild beasts
60 951|Lugal-im-ru-a|Ur-{d}…|presentation, second goddess
60 1002|Lugal-lù-šà(g)-šà(g)|Mir-ša(g)-sag|adoration
60 765|Lugal-ti-ra-aš|Lù-{d}Ba-ú|presentation
60 863,995,997|Lugal-ti-ra-aš|Na-mu|presentation, small worshipper behind deity
60 757|Nam-mah|Lul-a|presentation
60 647|Nam-zi-tar-ra|Ur-{d}Lama|
60 999|{d}Nannar-ki-ág|Na-ni|presentation
60 952|Pi-pi||presentation, god with cup
60 996|Šes-kal-la|Ur-ab-ba|eagle
60 978|Ur-ab-ba|Ba-zi|adoration, eagle
60 954|Ur-{d}Adad||
60 953|Ur-{d}Ba-ú|Lugal-šà(g)-…|small worshipper in cartouche
60 991|Ur-{d}Ba-ú|Lugal-uru-da|presentation, eagle, reclining lion
60 979|Ur-é-ninnu|Al-la-mu|presentation, eagle
60 636|Ur-{d}En-lil-lá|Dú(g)-šà(g)|
60 781|Ur-{d}Gál-alim|Pa(g)-ru|Gilgameš and Ea-bani, lion and bull, eagle
60 946|Ur-{d}Gál-alim|Ad-mu|presentation, lion-headed eagle, young goat, horned goddess
60 998|Ur-{d}Ka-di|Lugal-ušumgal|presentation
60 766|Ur-{d}Lama|Gu-za-li|presentation, second goddess
60 861|Ur-mes|Gù-de-a|presentation
60 749|Ur-mes|Ú-da|presentation, second goddess, bird, crescent
60 701|Ur-nigin-gar|Lù-uš-gi-na|
60 993|Ur-{d}Nin-mar-ki|Lù-{d}Na-rú-a|presentation, eagle
60 835|Ur-{d}Nin-mar-ki|Lugal-ušumgal|Gilgameš and Ea-bani, large bird
61 782|Ur-{d}Nin-mar-ki|Nam-ha-ni|presentation, second goddess
61 837|Ur-{d}Nin-…|Lù-…|presentation, small figure in cartouche
61 617,951|Ur-{d}Nun-gal|Erin-da|presentation, enthroned god with curved weapon, reclining lion
61 907|Ur-šà(g)-ga|Ur-gu-la|presentation, eagle, bird
61 945|Ur-šà(g)-ga-mu|Lugal-ka-gi-na|three conifers, small figure
61 836|…|…{d}Nin-mar-ki|presentation
61 998|…|Lugal-ninni-za|
"""

# ITT II/1 p. 1 nn. 2–4.
RTC = {731: 401, 733: 295, 734: 307, 748: 290, 751: 291, 759: 289}
LOUVRE = {626, 735, 739, 894}
DESTROYED = {
    657, 659, 662, 669, 670, 671, 676, 678, 681, 706, 716, 780, 784,
    797, 818, 870, 956, 965, 975, 1000, 1015, 1017, 1035,
}
MISSING = {
    814, 874, 891, 900, 958, 1001, 1009, 1011, 1014, 1018, 1025,
    1027, 1028, 1029, 1031, 1032, 1033, 1034,
}

# ITT II/1 p. 2, inventory 2450–2543 and nn. 4–5. Positive lists only.
SEALS = {
    2458, 2462, 2597, 2605, 2620, 2626, 2627, 2634, 2682, 2683,
    2700, 2703, 2704, 2706, 2707, 2710, 2711, 2714, 2718, 2722,
    2724, 2725, 2727, 2730, *range(2732, 2740), *range(2741, 2747),
    2748, 2753, 2758, 3217, 3321, 3327, 3333, 3379, 3385, 3399, 3412,
    3414, 3418, 3426, *range(3820, 3922), *range(4198, 4268),
}

# Distinguish an explicit "de large" or "l." from an unnamed second measure.
EXPLICIT_WIDTH = {620, 631, 723, 726, 728, 732, 871, 873}
AXES = {
    "": "height", "u": "first_dimension", "d": "diameter", "w": "width",
    "g": "greatest_dimension", "G": "greatest_diameter", "t": "section_height",
}
FORMS = {
    "C": "case-tablet", "Q": "simple tablet", "O": "clay piece inscribed on one side",
    "T": "basket label", "K": "conical bulla", "Y": "bulla",
    "b": "bulla of triangular cross-section", "N": "lenticular tablet",
    "c": "cylinder", "E": "envelope", "H": "tablet with envelope",
}
CONDITION = {
    "D": "destroyed by humidity",
    "M": "missing at inventory",
    "F": "fragment",
    "B": "burnt to powder with charred remains of suspension cord",
    "R": "in ruins",
    "V": "reverse damaged or in poor condition",
    "X": "reverse destroyed",
    "I": "reverse illegible",
    "J": "reverse almost illegible",
    "Z": "only reverse preserved",
    "a": "obverse damaged",
    "c": "clay disintegrating from humidity (p. 58 n. 1)",
}
SEAL_FEATURES = {
    "P": "presentation", "A": "adoration", "W": "effaced",
}
EXTRA = {
    617: "Multiple impressions of one seal.",
    636: "Star and crescent above a small worshipper, spread-winged eagle below the cartouche. Note 1 compares no. 2590 without specifying the publication.",
    701: "Eagle in front of the god, long-necked bird behind.",
    709: "Seal announced in the text, also indexed on p. 59.",
    736: "Straight and curved numeral forms together.",
    763: "The catalogue describes a seal shared between father and son (p. 24 n. 4).",
    805: "Genouillac considered this the smallest di-til-la then known.",
    839: "The legend invokes Gudea, governor of Lagaš. The servant's name is incomplete.",
    836: "The entry gives the partial name ending in Nin-mar-ki directly. The index puts it after a filiation.",
    853: "Flat, inscribed on both faces.",
    866: "Goddess in adoration behind the worshipper. The seal is dedicated to Gimil-Sin.",
    892: "Beginning and end of the list missing.",
    899: "Four preserved columns. The author suggests five or six originally.",
    904: "Four or five columns.",
    937: "Enthroned king with vessel facing the grand vizier with staff.",
    943: "The entry describes an eagle. The index groups this with 911 under a winged creature.",
    950: "Date and seal on envelope. First name printed Íb-ku-ša in the entry and Íl-ku-ša in the index.",
    951: "Envelope alone.",
    954: "The name Ur-Adad is queried in the entry.",
    980: "The entry queries the father's name.",
    984: "Adoration tentative in the entry.",
    991: "Reclining lion tentative in the entry.",
    993: "Presentation tentative in the entry.",
    998: "Imprint of axial reed and schematic illustration.",
    999: "Schematic illustration. The entry queries the name restored in brackets.",
    1002: "Adoration tentative in the entry.",
    1036: "Six inscribed columns and one blank. Examination curtailed due to fragility.",
    1037: "Second of seven columns destroyed. Examination curtailed due to fragility.",
}
# Readings in the catalogue summary of the text, distinct from inspected
# impressions and the index of legends. "Au nom de" is explicit in the
# separate list below. An index association alone supplies no proxy name.
SEAL_MENTIONS = {
    630: ["Ur-nigin-gar", "Lù-ba-gá", "Lù-{d}Nin-gir-su"],
    635: ["Ur-{d}Igi-zi-bar-ra"],
    636: ["Ur-{d}En-lil-là"],
    642: ["Ur-šu-ga-lam-ma"],
    647: ["Nam-zi-tar-ra"],
    664: ["Ur-{d}Nina"],
    689: ["Ur-{d}Da-mu, butcher"],
    690: ["Lù-Gù-de-a"],
    701: ["Ur-nigin-gar"],
    702: ["Ur-{d}Da-mu, head of the weavers"],
    709: ["Lù-{d}Nin-dar-a, son of Lù-{d}Babbar"],
    710: ["Ba-na-ti(l)"],
    755: ["Lù-mah"],
    757: ["Nam-mah"],
    763: ["{d}Dun-gi-ba-ni"],
    764: ["Ur-{d}Giš-bar-è"],
    765: ["Lugal-Ti-ra-aš"],
    776: ["Ur-gě-par, son of Šu-na"],
    782: ["Ur-{d}Nin-mar-ki"],
    792: ["Lù-pal-šà(g)-ga"],
    800: ["Im-ti-dam"],
    844: ["Lù-{d}Ba-ú"],
    857: ["Na-ni"],
    860: ["Lù-{d}Nin-šah"],
    861: ["Ur-mes, son of Gù-de-a"],
    907: ["Ur-šà(g)-ga"],
    937: ["grand vizier"],
    940: ["Dù(g)-ga-zi-da"],
    942: ["Nig-ú-ru(m), son of Gù-de-a"],
    945: ["Ur-šà(g)-[ga-mu]"],
    947: ["Dù(g)-…"],
    952: ["[…]-{d}Ba-ú, mar-tu"],
    976: ["Iš-gu-un-é-a"],
    979: ["Ur-é-ninnu, son of Al-la-mu"],
    981: ["A-a-kal-la, son of Ur-{d}Nu-muš-da"],
}
ON_BEHALF_OF = {
    664: "the chiefs", 702: "Ur-gar", 764: "Ba-gu-za-na",
    765: "Ur-{d}Sahar-{d}Ba-ú, priest of Ningirsu", 844: "Lù-uš-gi-na",
    861: "Lù-{d}Dumu-zi",
}
# Individual historical observations on six basket labels. The microscope
# note on p. 64 is a separate observation on a differently enumerated group.
BASKETS = {
    651: "Payments recorded by Šes-du(g)-ga and Lugal-amar-azag, kept in the Gimil-Sin weaving workshop. Tig-ab-ba, year of the defeat of Simurru.",
    695: "Festival offerings to deities and temples, including those at Tigabba and Tigabba-gula. Year of the defeat of Harši.",
    704: "A burnt piece of the suspension cord was still discernible among the tablet remains.",
    713: "Payment accounts for he-dùr. Year names include the Antelope boat, Simanu, construction of the western wall, the following year and the great stele.",
    787: "Large tablets (dub-gid-da) from Girsu to Tigabba. Year 1 of Gimil-Sin.",
    810: "Judgments attributed to the judges Lù-{d}X, Lù-ib-gal, Lù-dingir-ra and Ur-{d}Ka-di. Year 1 of Gimil-Sin.",
}
# Explicit comparisons in the entries. An index grouping alone is insufficient.
SAME_SEAL = {840: 839, 858: 839, 997: 995}
PARALLEL = {734: 892, 892: 734, 922: 916, 927: 916}
# Explicit cross-references to phrases, described practices and commodities.
# Only the 'PARALLEL' entries have an explicit claim of similarity between
# larger texts. These references do not establish another copy of a text.
COMPARISONS = (
    (728, "17", "ITT", 745, "dismissed personnel"),
    (746, "21", "RTC", 293, "translation of a legal phrase, n. 1"),
    (791, "27", "ITT", 761, "libation and offerings"),
    (805, "28", "RTC", 298, "name of the governor"),
    (892, "37", "ITT", 849, "proposed reading ubbihu, n. 2"),
    (892, "38", "ITT", 755, "pitch"),
    (909, "43", "ITT", 902, "reading of a textile term"),
    (921, "45", "ITT", 914, "terminology of a labour account"),
    (929, "47", "ITT", 746, "challenge to witnesses, n. 1"),
    (929, "47", "RTC", 293, "alternative reading of a legal phrase, n. 1"),
    (960, "52", "ITT", 929, "challenge to witnesses"),
)
SEAL_COUNTS = {951: 3, 977: 2, 992: 2, 998: 3}
PELAGAUD = {733: 111, 748: 108, 751: 103, 759: 105}
# II/2, unpaginated appendix, n64, reports an 1895 excavation group.
# Retain the printed numbers and alternative descriptions without conflating
# them with the same numbers in the 1894 group of II/1.
APPENDIX = {
    1001: "seal of Allamu, son of Ursagga",
    1003: "Gimil-Sin year formula ending ba-a-keš",
    1004: "fish account, year 42 of Dungi",
    1023: "offerings to Gudea and Dunpae at new moon and on the fifteenth",
    1024: "mentions several temples",
    1026: "name I-bi-{d}Dun-gi",
    1027: "Ba-ú-è-a, wife of the grand vizier, year 3 of Gimil-Sin",
    1028: "Ba-ú-è-a, wife of the grand vizier, year 3 of Gimil-Sin",
    1034: "judgment fragment concerning slavery",
}
VOLUMES = {
    "I": ("inventairedestab01consuoft", "F. Thureau-Dangin", "1910", 57991),
    "II/1": ("p1inventairedestab02consuoft", "H. de Genouillac", "1910", 17906),
    "II/2": ("inventairedestab02consuoft", "H. de Genouillac", "1911", 17906),
}


def page_url(part, page):
    """First printed page is at n10 in each of these three Toronto scans."""
    scan = VOLUMES[part][0]
    index = 64 if page == "Appendix" else int(str(page).split("-")[0]) + 9
    return f"https://archive.org/details/{scan}/page/n{index}/mode/1up"


def citation(part, pages, n=None, kind="historical_catalogue"):
    _, author, year, publication_id = VOLUMES[part]
    pages = str(pages)
    ref = pages if pages == "Appendix" else ("pp. " if "-" in pages else "p. ") + pages
    if n is not None:
        ref += f", no. {n}"
    return {
        "key": f"cdli:{publication_id}", "designation": f"ITT {part}",
        "type": kind, "reference": ref, "authors": author, "year": year,
        "url": page_url(part, pages),
    }


def measurement(n, token, year, *, fragment=False):
    """Normalize millimetres without estimating absent axes or restoring damage."""
    unit = "cm" if token.endswith("cm") else "mm"
    parts = token.removesuffix("cm")
    prefix = "" if parts[0].isdigit() else parts[0]
    numbers = parts[len(prefix):].split("x")
    if len(numbers) > 3 or len(numbers) == 3 and n != 873:
        raise ValueError(f"Unknown dimensions at {n}")
    second = ("height" if prefix == "d" else
              "width" if n in EXPLICIT_WIDTH else "second_dimension")
    axes = [AXES[prefix], second, "maximum_thickness"]
    result = {"reported_unit": unit, "catalogue_year": year}
    if fragment:
        result["measured_part"] = "fragment"
    for label, size in zip(axes, numbers):
        value = float(size) * (10 if unit == "cm" else 1)
        if not value.is_integer() or value <= 0:
            raise ValueError(f"Check precision at {n}")
        result[f"{label}_mm"] = int(value)
    return result


def entries():
    """Load item-specific historical observations. Return fresh dicts each time."""
    items = {}
    for line in ITEMS.splitlines():
        pages, number, size, features, *subject = line.split(maxsplit=4)
        n = int(number)
        if n in items:
            raise ValueError(f"Duplicate historical entry {n}")
        item = items[n] = {"part": "II/1", "pages": pages}
        if size != "-":
            item["dimensions"] = measurement(n, size, "1910", fragment="F" in features)
            if "-" in pages:
                item["measurement_page"] = pages.split("-")[-1]
        if subject:
            item["subject_gloss"] = subject[0]
        for feature in features:
            if feature in FORMS:
                item["form"] = FORMS[feature]
            if feature in CONDITION:
                item.setdefault("reported_condition", []).append(CONDITION[feature])
            if feature in SEAL_FEATURES:
                item.setdefault("seal_features", []).append(SEAL_FEATURES[feature])
            if feature.isdigit():
                item["columns_reported"] = int(feature)
            elif feature not in FORMS | CONDITION | SEAL_FEATURES and feature not in "-LSU":
                raise ValueError(f"Unknown feature for {n} in {features}")
        if "S" in features:
            item["seal_described"] = True
        if n in SEAL_COUNTS:
            item["seal_count"] = SEAL_COUNTS[n]
        if n in SEAL_MENTIONS:
            notice = {"names_or_offices": SEAL_MENTIONS[n], "scope": "text as summarized in the catalogue"}
            if n in ON_BEHALF_OF:
                notice["on_behalf_of"] = ON_BEHALF_OF[n]
            item["seal_mention"] = notice
        if n in BASKETS:
            item["basket_label_note"] = BASKETS[n]
        if "U" in features or "O" in features or "c" in features:
            item["material"] = "unfired clay" if "U" in features else "clay"
        if n in (838, 839, 840, 841, 842, 843, 996, 997):
            item["form_basis"] = "idem in consecutive entries"
        if "L" in features:
            item["transfer"] = {
                "destination": "Louvre", "recipient": "M. Heuzey",
                "decree_date": "1896-07-21", "source_page": "1",
            }
        if n in EXTRA:
            item["note"] = EXTRA[n]
        if n in RTC:
            item["earlier_reference"] = f"Thureau-Dangin, RTC {RTC[n]}"
        if n in PELAGAUD:
            item["translation_reference"] = f"Pélagaud, Babyloniaca III, p. {PELAGAUD[n]}"
        if n == 793:
            item["earlier_reference"] = "Thureau-Dangin, Recueil de travaux XIX, p. 186"
        if n == 763:
            item["earlier_reference"] = "Scheil, Notes d’Épigraphie XXV, 6 (RT XIX)"
        if n == 941:
            item["alternative_number"] = "724bis"
            item["alternative_number_pages"] = ["16", "49"]
        if n == 1022:
            item["same_tablet_fragment_as"] = "1021"
        if n in SAME_SEAL:
            item["same_seal_as"] = str(SAME_SEAL[n])
        if n in PARALLEL:
            item["comparable_text"] = str(PARALLEL[n])

    for row in LEGENDS.splitlines():
        values, head, father, imagery = row.split("|")
        page, numbers = values.split()
        record = {"page": page, "name": head, "url": page_url("II/1", page)}
        if father:
            record["father"] = father
        if imagery:
            record["motifs"] = imagery.split(", ")
        if "," in numbers:
            record["grouped_numbers"] = numbers.split(",")
        for number in numbers.split(","):
            items[int(number)].setdefault("seal_index", []).append(record)

    add_subjects(items)

    items[1426] = {
        "part": "I", "pages": "27",
        "dimensions": measurement(1426, "u54x40", "1910", fragment=True),
        "reported_condition": ["bottom missing"],
        "subject_gloss": "list of men and their supervisors",
        "material": "unfired clay", "material_basis": "ITT I p. 1, all catalogued tablets",
    }
    items[3160] = {
        "part": "II/2", "pages": "18",
        "dimensions": measurement(3160, "105x160", "1911", fragment=True),
        "reported_condition": ["fragment"], "columns_reported": 6,
        "subject_gloss": "oxen and donkeys", "period_in_entry": "Ur",
    }
    return items
