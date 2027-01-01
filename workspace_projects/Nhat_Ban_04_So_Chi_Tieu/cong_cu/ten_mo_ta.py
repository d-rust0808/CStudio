"""Titles and descriptions of film 4 in eight languages -> exports/ten_mo_ta_8_thu_tieng.json"""
import json
from pathlib import Path

F = Path(__file__).parents[1]
TIME = ["0:00", "1:36", "3:13", "4:34", "6:23", "8:21", "10:18", "12:14"]
SOURCES = """https://www.fujinnotomo.co.jp/news/kakeibo120th/
https://www.zentomo.jp/about/
https://www.zentomo.jp/kakeibonokai/
https://www.federalreserve.gov/publications/2026-economic-well-being-of-us-households-in-2025-executive-summary.htm
https://www.sparkasse.de/service/beratungsdienst-geld-und-haushalt.html
https://besci.org/papers/cheema-soman-2011
https://www.thenationalnews.com/business/in-the-new-year-a-savings-tip-for-hired-help-1.521702
https://doi.org/10.1086/380085
https://www.iser.osaka-u.ac.jp/static/resources/docs/dp/2024/DP1264.pdf
https://www.nber.org/papers/w33181"""
# title | opening | story | "try it" + five steps | care | question | chapters word + 8 | sources word | AI note | tags
A = dict(
    en=(
        "Where Did Your Paycheck Go? Japan Decides Before It Arrives",
        "Payday is three days away and the money is nearly gone. You bought nothing big. So where did it go?",
        "At the end of 1904, a woman in Japan named Hani Motoko offered families an account book where the plan was written before the spending. It is still published today, and people still meet to open their books together. Pip, a small felt globe, helps one tired mother try the idea at her kitchen table with five bowls and a handful of coins.",
        "Try it at home:",
        ["Write what you expect to earn in a year and divide it by twelve.", "First bowl: what you will keep, even if it is only a few coins.", "Second bowl: what must be paid. Third: food. Fourth: daily life. Fifth: something that makes the month worth living.", "Each evening, write one line: what left, and from which bowl.", "Choose one evening a month to open it again, beside someone you trust."],
        "The five bowls are Pip's simple way to begin, not Hani's full method. This video is general information, not financial advice. If your bills are bigger than your pay, a nonprofit credit counselor can help.",
        "Which bowl runs empty first in your home? Tell Pip in the comments.",
        "Chapters:", ["Three Days Before Payday", "The Receipts Come Too Late", "A Book for the Year Ahead", "Before the Money Arrives", "Let's Open the Account Books", "Five Bowls", "When a Book Is Not Enough", "The Night Before Payday"],
        "Sources:", "The pictures in this video are AI-generated illustrations. The people shown are not real people.", "#Japan #Kakeibo #Budgeting",
    ),
    vi=(
        "Lương đi đâu hết? Người Nhật chia tiền từ trước khi lương về",
        "Còn ba ngày mới có lương mà tiền đã gần cạn. Bạn không mua gì lớn. Vậy tiền đi đâu?",
        "Cuối năm 1904, một phụ nữ Nhật tên Hani Motoko đưa tới các gia đình một cuốn sổ chi tiêu, trong đó kế hoạch được viết ra trước khi tiêu. Cuốn sổ ấy tới nay vẫn được phát hành, và vẫn có người gặp nhau để cùng mở sổ. Pip, quả địa cầu bằng nỉ, giúp một người mẹ làm thử ngay trên bàn bếp với năm cái bát và một nắm đồng xu.",
        "Làm thử ở nhà:",
        ["Ghi số tiền bạn trông đợi kiếm được cả năm, rồi chia cho mười hai.", "Bát một: phần giữ lại, dù chỉ vài đồng.", "Bát hai: thứ buộc phải trả. Bát ba: tiền ăn. Bát bốn: chuyện hằng ngày. Bát năm: một điều khiến tháng đó đáng sống.", "Mỗi tối ghi một dòng: tiền gì đã đi, từ bát nào.", "Mỗi tháng chọn một tối mở lại, bên cạnh người bạn tin."],
        "Năm cái bát là cách bắt đầu đơn giản của Pip, không phải trọn phương pháp của bà Hani. Phim chỉ cung cấp thông tin chung, không phải lời khuyên tài chính. Nếu khoản phải trả lớn hơn lương, hãy tìm nơi tư vấn nợ phi lợi nhuận.",
        "Nhà bạn, bát nào cạn trước? Kể cho Pip nghe nhé.",
        "Các chương:", ["Ba ngày trước kỳ lương", "Hóa đơn tới quá muộn", "Cuốn sổ cho năm trước mặt", "Trước khi tiền về", "Nào, mở sổ ra", "Năm cái bát", "Khi một cuốn sổ là chưa đủ", "Đêm trước ngày lương"],
        "Nguồn:", "Hình trong phim là minh họa do AI tạo ra. Những người trong hình không phải người thật.", "#NhatBan #Kakeibo #ChiTieu",
    ),
    es=(
        "¿Adónde se fue tu sueldo? En Japón lo deciden antes de cobrar",
        "Faltan tres días para cobrar y casi no queda dinero. No compraste nada grande. Entonces, ¿adónde se fue?",
        "A finales de 1904, una mujer japonesa llamada Hani Motoko ofreció a las familias un libro de cuentas donde el plan se escribía antes que el gasto. Todavía se publica, y todavía hay quienes se reúnen para abrir sus libros juntas. Pip, un pequeño globo terráqueo de fieltro, ayuda a una madre cansada a probar la idea en su cocina con cinco cuencos y un puñado de monedas.",
        "Pruébalo en casa:",
        ["Escribe lo que esperas ganar en un año y divídelo entre doce.", "Primer cuenco: lo que vas a guardar, aunque sean unas pocas monedas.", "Segundo: lo que hay que pagar. Tercero: la comida. Cuarto: la vida diaria. Quinto: algo que haga que el mes valga la pena.", "Cada noche escribe una línea: qué salió y de qué cuenco.", "Elige una noche al mes para volver a abrirlo, junto a alguien de confianza."],
        "Los cinco cuencos son la forma sencilla de empezar que propone Pip, no el método completo de Hani. Este video es información general, no asesoramiento financiero. Si tus facturas superan tu sueldo, busca un asesor de crédito sin fines de lucro.",
        "¿Qué cuenco se vacía primero en tu casa? Cuéntaselo a Pip.",
        "Capítulos:", ["Tres días antes de cobrar", "Los recibos llegan tarde", "Un libro para el año que viene", "Antes de que llegue el dinero", "Abramos los libros de cuentas", "Cinco cuencos", "Cuando un libro no basta", "La noche antes de cobrar"],
        "Fuentes:", "Las imágenes de este video son ilustraciones generadas con IA. Las personas que aparecen no son reales.", "#Japón #Kakeibo #Ahorro",
    ),
    pt=(
        "Para onde foi o seu salário? No Japão, decidem antes de receber",
        "Faltam três dias para o pagamento e o dinheiro quase acabou. Você não comprou nada grande. Então, para onde foi?",
        "No fim de 1904, uma mulher japonesa chamada Hani Motoko ofereceu às famílias um livro de contas em que o plano era escrito antes do gasto. Ele ainda é publicado, e ainda há quem se reúna para abrir os livros. Pip, um pequeno globo de feltro, ajuda uma mãe cansada a testar a ideia na mesa da cozinha com cinco tigelas e um punhado de moedas.",
        "Experimente em casa:",
        ["Escreva quanto espera ganhar no ano e divida por doze.", "Primeira tigela: o que você vai guardar, mesmo que sejam poucas moedas.", "Segunda: o que tem de ser pago. Terceira: comida. Quarta: o dia a dia. Quinta: algo que faça o mês valer a pena.", "Toda noite, escreva uma linha: o que saiu e de qual tigela.", "Escolha uma noite por mês para abrir de novo, ao lado de alguém de confiança."],
        "As cinco tigelas são o jeito simples do Pip de começar, não o método completo de Hani. Este vídeo é informação geral, não orientação financeira. Se as contas são maiores que o salário, procure orientação de crédito sem fins lucrativos.",
        "Qual tigela esvazia primeiro na sua casa? Conte para o Pip.",
        "Capítulos:", ["Três dias antes do pagamento", "Os recibos chegam tarde", "Um livro para o ano que vem", "Antes de o dinheiro chegar", "Vamos abrir os livros de contas", "Cinco tigelas", "Quando um livro não basta", "A noite antes do pagamento"],
        "Fontes:", "As imagens deste vídeo são ilustrações geradas por IA. As pessoas mostradas não são reais.", "#Japão #Kakeibo #Orçamento",
    ),
    fr=(
        "Où est passée votre paie ? Au Japon, on décide avant de la toucher",
        "La paie arrive dans trois jours et il ne reste presque rien. Vous n'avez rien acheté de gros. Alors, où est passé l'argent ?",
        "À la fin de 1904, une Japonaise nommée Hani Motoko a proposé aux familles un livre de comptes où le plan s'écrivait avant la dépense. Il paraît encore aujourd'hui, et on se réunit encore pour ouvrir ces livres ensemble. Pip, un petit globe en feutre, aide une mère fatiguée à essayer l'idée sur la table de sa cuisine, avec cinq bols et une poignée de pièces.",
        "À essayer chez vous :",
        ["Notez ce que vous pensez gagner dans l'année et divisez par douze.", "Premier bol : ce que vous gardez, même quelques pièces.", "Deuxième : ce qui doit être payé. Troisième : la nourriture. Quatrième : la vie quotidienne. Cinquième : quelque chose qui rend le mois agréable.", "Chaque soir, écrivez une ligne : ce qui est parti, et de quel bol.", "Choisissez un soir par mois pour le rouvrir, à côté d'une personne de confiance."],
        "Les cinq bols sont la façon simple de commencer proposée par Pip, pas la méthode complète de Hani. Cette vidéo donne des informations générales, pas un conseil financier. Si vos factures dépassent votre paie, un conseiller en crédit à but non lucratif peut vous aider.",
        "Quel bol se vide en premier chez vous ? Dites-le à Pip.",
        "Chapitres :", ["Trois jours avant la paie", "Les tickets arrivent trop tard", "Un livre pour l'année à venir", "Avant que l'argent arrive", "Ouvrons les livres de comptes", "Cinq bols", "Quand un livre ne suffit pas", "La veille de la paie"],
        "Sources :", "Les images de cette vidéo sont des illustrations générées par IA. Les personnes montrées ne sont pas réelles.", "#Japon #Kakeibo #Budget",
    ),
    de=(
        "Wo ist dein Gehalt geblieben? In Japan entscheidet man vorher",
        "In drei Tagen kommt das Gehalt, und das Geld ist fast weg. Du hast nichts Großes gekauft. Wo ist es also geblieben?",
        "Ende 1904 bot eine Japanerin namens Hani Motoko Familien ein Haushaltsbuch an, in dem der Plan vor der Ausgabe geschrieben wurde. Es erscheint bis heute, und noch immer treffen sich Menschen, um ihre Bücher gemeinsam zu öffnen. Pip, ein kleiner Globus aus Filz, hilft einer müden Mutter, die Idee am Küchentisch mit fünf Schalen und einer Handvoll Münzen auszuprobieren.",
        "Probier es zu Hause:",
        ["Schreib auf, was du im Jahr zu verdienen erwartest, und teile es durch zwölf.", "Erste Schale: was du behältst, auch wenn es nur ein paar Münzen sind.", "Zweite: was bezahlt werden muss. Dritte: Essen. Vierte: Alltag. Fünfte: etwas, das den Monat lebenswert macht.", "Schreib jeden Abend eine Zeile: was ging, und aus welcher Schale.", "Wähle einen Abend im Monat, um es wieder zu öffnen, neben jemandem, dem du vertraust."],
        "Die fünf Schalen sind Pips einfacher Einstieg, nicht Hanis ganze Methode. Dieses Video bietet allgemeine Informationen, keine Finanzberatung. Wenn die Rechnungen größer sind als dein Gehalt, hilft eine gemeinnützige Schuldnerberatung.",
        "Welche Schale ist bei dir zuerst leer? Schreib es Pip.",
        "Kapitel:", ["Drei Tage vor dem Zahltag", "Die Kassenbons kommen zu spät", "Ein Buch für das kommende Jahr", "Bevor das Geld kommt", "Schlagen wir die Bücher auf", "Fünf Schalen", "Wenn ein Buch nicht reicht", "Der Abend vor dem Zahltag"],
        "Quellen:", "Die Bilder in diesem Video sind KI-generierte Illustrationen. Die gezeigten Menschen sind keine echten Personen.", "#Japan #Kakeibo #Haushaltsbuch",
    ),
    ja=(
        "給料はどこへ消えた？入る前に決める、日本の家計簿",
        "給料日まであと三日なのに、お金はほとんど残っていません。大きな買い物もしていないのに、どこへ消えたのでしょう？",
        "一九〇四年の末、羽仁もと子は、使う前に計画を書く家計簿を家庭に届けました。今も毎年出版され、家計簿を一緒に開く集まりも続いています。フェルトの小さな地球儀ピップが、疲れた一人の母親と、台所のテーブルで五つの器とひと握りの硬貨を使って試してみます。",
        "家で試すなら：",
        ["一年に入る見込みの額を書き、十二で割る。", "一つ目の器は残しておく分。数枚の硬貨でもかまいません。", "二つ目は必ず払うもの、三つ目は食費、四つ目は日々の暮らし、五つ目はその月を楽しみにする何か。", "毎晩一行、何がどの器から出たかを書く。", "月に一晩、信頼できる人のそばでまた開く。"],
        "五つの器はピップが提案する簡単な始め方で、羽仁の方法そのものではありません。この動画は一般的な情報で、金融の助言ではありません。支払いが収入を超えるときは、公的または非営利の相談窓口をご利用ください。",
        "あなたの家で最初に空になる器はどれですか？ピップに教えてください。",
        "チャプター：", ["給料日の三日前", "レシートでは遅すぎる", "これからの一年の本", "お金が入る前に", "家計簿をひらこう", "五つの器", "家計簿だけでは足りないとき", "給料日の前の夜"],
        "出典：", "この動画の映像はAIで作成したイメージです。登場する人物は実在しません。", "#日本 #家計簿 #節約",
    ),
    ko=(
        "월급은 어디로 갔을까? 들어오기 전에 정하는 일본의 가계부",
        "월급날까지 사흘, 돈은 거의 남지 않았습니다. 큰 것을 산 적도 없는데 어디로 갔을까요?",
        "1904년 말, 일본의 하니 모토코는 쓰기 전에 계획을 먼저 적는 가계부를 가정에 내놓았습니다. 지금도 해마다 나오고, 함께 가계부를 펴는 모임도 이어지고 있습니다. 펠트로 만든 작은 지구본 핍이 지친 한 엄마와 함께 부엌 식탁에서 그릇 다섯 개와 동전 한 줌으로 해 봅니다.",
        "집에서 해 보기:",
        ["한 해 동안 벌 것으로 예상하는 돈을 적고 열둘로 나눕니다.", "첫 번째 그릇: 남겨 둘 돈. 동전 몇 개라도 좋습니다.", "두 번째는 꼭 내야 할 것, 세 번째는 식비, 네 번째는 일상, 다섯 번째는 그 달을 살 만하게 하는 무언가.", "저녁마다 한 줄, 무엇이 어느 그릇에서 나갔는지 적습니다.", "한 달에 하루 저녁, 믿는 사람 곁에서 다시 폅니다."],
        "다섯 그릇은 핍이 제안하는 쉬운 시작이며, 하니의 방법 전부가 아닙니다. 이 영상은 일반 정보이며 금융 조언이 아닙니다. 낼 돈이 월급보다 크다면 비영리 신용 상담 기관의 도움을 받으세요.",
        "당신의 집에서는 어느 그릇이 먼저 비나요? 핍에게 알려 주세요.",
        "챕터:", ["월급날 사흘 전", "영수증은 너무 늦다", "앞으로의 한 해를 위한 책", "돈이 들어오기 전에", "가계부를 폅시다", "다섯 그릇", "책만으로 부족할 때", "월급 전날 밤"],
        "출처:", "이 영상의 그림은 AI로 만든 이미지입니다. 등장하는 사람들은 실존 인물이 아닙니다.", "#일본 #가계부 #절약",
    ),
)
out = {}
for l, (ten, a, b, th, steps, care, ask, cw, ch, sw, ai, tags) in A.items():
    assert len(ten) <= 100 and len(ch) == 8 and len(steps) == 5, l
    out[l] = dict(ten=ten, mota="\n\n".join([
        a, b, "\n".join([th, *(f"{i}. {s}" for i, s in enumerate(steps, 1))]), care, ask,
        "\n".join([cw, *(f"{t} {c}" for t, c in zip(TIME, ch))]), sw + "\n" + SOURCES, ai, tags]))
    assert len(out[l]["mota"].encode()) < 5000 and "<" not in out[l]["mota"], (l, len(out[l]["mota"].encode()))
    print(l, len(ten), len(out[l]["mota"]))
(F / "exports" / "ten_mo_ta_8_thu_tieng.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
