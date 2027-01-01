"""Titles and descriptions of film 5 in eight languages -> exports/ten_mo_ta_8_thu_tieng.json"""
import json
from pathlib import Path

F = Path(__file__).parents[1]
TIME = ["0:00", "1:33", "3:13", "4:58", "6:57", "8:25", "10:26", "12:40"]
SOURCES = """https://tenki.jp/heatshock/
https://www.tokyo-gas.co.jp/Press/20171002-05.html
https://pmc.ncbi.nlm.nih.gov/articles/PMC7689703
https://www.caa.go.jp/policies/policy/consumer_safety/caution/caution_084/
https://www.mlit.go.jp/shoene-jutaku/health-effects/index.html
https://www.env.go.jp/earth/ondanka/kateico2tokei/energy/detail/11/
https://megaphone.school-voice-pj.org/2022/11/post-2156/
https://magazine.medlineplus.gov/article/hypothermia-and-frostbite-easier-to-develop-than-you-might-think
https://www.energystar.gov/saveathome/seal_insulate/identify-problems-you-want-fix/diy-checks-inspections
https://cpsc.gov/Newsroom/News-Releases/2026/Keep-Warm-and-Safe-This-Winter-Tips-for-Using-Generators-Furnaces-and-Space-Heaters
https://www.usa.gov/help-with-energy-bills"""
# title | opening | story | "try it" + five steps | care | question | chapters word + 8 | sources word | AI note | tags
A = dict(
    en=(
        "Heat On, House Still Cold? Japan Forecasts the Weather Indoors",
        "The thermostat says seventy, and you are on your own sofa in a coat. So where is the cold coming from?",
        "In Japan, a weather site publishes a forecast for a place no weather map shows: the inside of people's homes. Pip, a small felt globe, follows it to a warm table, to a little room beside the bath, and to three students who warmed one freezing classroom. Then a family in Michigan makes a forecast for its own house, with one cheap thermometer.",
        "Try it tonight:",
        ["Carry one thermometer through the house, an hour in each room.", "Draw the house and mark the coldest places.", "Move a wet hand around the window frame to feel where air leaks in.", "Put a rolled towel along the bottom of a drafty door, and close the curtains at dusk.", "Warm the bathroom before an older person bathes, and ask them to tell somebody before going in."],
        "Keep a portable heater three feet from anything that can burn, plug it straight into the wall, and turn it off before anybody sleeps. This video is general information, not medical advice. If your heart or blood pressure worries you, ask your doctor about hot baths.",
        "Which room was the coldest in your home? Tell Pip in the comments.",
        "Chapters:", ["Seventy Degrees and Cold Feet", "Tomorrow, Indoors", "The Warm Table", "The Room Nobody Sits In", "The Coldest Place, the Warmest Homes", "Three Students and a Cold Classroom", "A Forecast for One House", "What a Towel Cannot Fix"],
        "Sources:", "The pictures in this video are AI-generated illustrations. The people shown are not real people.", "#Japan #WinterTips #ColdHouse",
    ),
    vi=(
        "Bật sưởi mà nhà vẫn lạnh? Người Nhật dự báo thời tiết trong nhà",
        "Máy sưởi chạy từ bữa tối mà bạn vẫn mặc áo khoác ngồi trên ghế nhà mình. Vậy cái lạnh từ đâu tới?",
        "Ở Nhật có một trang thời tiết đăng dự báo cho một nơi không bản đồ nào vẽ: bên trong nhà của mọi người. Pip, quả địa cầu bằng nỉ, đi theo bản dự báo ấy tới chiếc bàn sưởi, tới căn phòng nhỏ cạnh phòng tắm, và tới ba học sinh đã làm ấm một lớp học lạnh cóng. Rồi một gia đình ở Michigan tự làm dự báo cho nhà mình, chỉ với một cái nhiệt kế rẻ tiền.",
        "Làm thử tối nay:",
        ["Mang một cái nhiệt kế đi khắp nhà, mỗi phòng một tiếng.", "Vẽ căn nhà ra giấy, đánh dấu chỗ lạnh nhất.", "Nhúng ướt tay rồi rà quanh khung cửa sổ để tìm chỗ gió lùa.", "Cuộn khăn chặn dưới khe cửa, kéo rèm lúc trời sập tối.", "Làm ấm phòng tắm trước khi người già vào tắm, và dặn họ báo một tiếng trước khi vào."],
        "Để máy sưởi cách mọi thứ dễ cháy một mét, cắm thẳng vào ổ tường, và tắt trước khi có ai đi ngủ. Phim chỉ cung cấp thông tin chung, không phải lời khuyên y tế. Nếu lo về tim hay huyết áp, hãy hỏi bác sĩ về việc tắm nước nóng.",
        "Nhà bạn, phòng nào lạnh nhất? Kể cho Pip nghe nhé.",
        "Các chương:", ["Hai mươi mốt độ mà chân vẫn lạnh", "Ngày mai, ở trong nhà", "Chiếc bàn ấm", "Căn phòng không ai ngồi", "Nơi lạnh nhất, nhà ấm nhất", "Ba học sinh và một lớp học lạnh", "Dự báo cho một căn nhà", "Điều một cái khăn không sửa được"],
        "Nguồn:", "Hình trong phim là minh họa do AI tạo ra. Những người trong hình không phải người thật.", "#NhatBan #MeoVat #MuaDong",
    ),
    es=(
        "¿Calefacción puesta y casa fría? Japón pronostica el tiempo en casa",
        "El termostato marca veintiún grados y estás en tu propio sofá con el abrigo puesto. ¿De dónde viene el frío?",
        "En Japón, una web del tiempo publica un pronóstico para un lugar que ningún mapa muestra: el interior de las casas. Pip, un pequeño globo terráqueo de fieltro, lo sigue hasta una mesa cálida, un cuartito junto al baño y tres estudiantes que abrigaron un aula helada. Luego una familia de Míchigan hace el pronóstico de su propia casa con un termómetro barato.",
        "Pruébalo esta noche:",
        ["Lleva un termómetro por la casa, una hora en cada habitación.", "Dibuja la casa y marca los lugares más fríos.", "Pasa la mano mojada por el marco de la ventana para notar por dónde entra el aire.", "Pon una toalla enrollada al pie de la puerta y cierra las cortinas al anochecer.", "Calienta el baño antes de que se bañe una persona mayor, y pídele que avise antes de entrar."],
        "Deja el calefactor portátil a un metro de todo lo que pueda arder, enchúfalo directamente a la pared y apágalo antes de que alguien se duerma. Este video es información general, no consejo médico. Si te preocupa tu corazón o tu presión, pregunta a tu médico por los baños calientes.",
        "¿Qué habitación era la más fría en tu casa? Cuéntaselo a Pip.",
        "Capítulos:", ["Veintiún grados y los pies fríos", "Mañana, dentro de casa", "La mesa cálida", "El cuarto donde nadie se sienta", "El lugar más frío, las casas más cálidas", "Tres estudiantes y un aula fría", "Un pronóstico para una casa", "Lo que una toalla no puede arreglar"],
        "Fuentes:", "Las imágenes de este video son ilustraciones generadas con IA. Las personas que aparecen no son reales.", "#Japón #Invierno #Hogar",
    ),
    pt=(
        "Aquecedor ligado e casa fria? O Japão prevê o tempo dentro de casa",
        "O termostato marca vinte e um graus, e você está de casaco no próprio sofá. De onde vem o frio?",
        "No Japão, um site de meteorologia publica a previsão para um lugar que nenhum mapa mostra: o interior das casas. Pip, um pequeno globo de feltro, segue essa previsão até uma mesa quente, um quartinho ao lado do banho e três alunos que aqueceram uma sala de aula gelada. Depois, uma família em Michigan faz a previsão da própria casa com um termômetro barato.",
        "Experimente hoje à noite:",
        ["Leve um termômetro pela casa, uma hora em cada cômodo.", "Desenhe a casa e marque os lugares mais frios.", "Passe a mão molhada em volta da janela para sentir por onde o ar entra.", "Ponha uma toalha enrolada no pé da porta e feche as cortinas ao anoitecer.", "Aqueça o banheiro antes do banho de uma pessoa idosa, e peça que ela avise antes de entrar."],
        "Deixe o aquecedor portátil a um metro de tudo o que possa queimar, ligue-o direto na parede e desligue antes que alguém durma. Este vídeo é informação geral, não orientação médica. Se o coração ou a pressão preocupam você, pergunte ao seu médico sobre banhos quentes.",
        "Qual cômodo era o mais frio da sua casa? Conte para o Pip.",
        "Capítulos:", ["Vinte e um graus e pés frios", "Amanhã, dentro de casa", "A mesa quente", "O cômodo onde ninguém se senta", "O lugar mais frio, as casas mais quentes", "Três alunos e uma sala fria", "A previsão de uma casa", "O que uma toalha não conserta"],
        "Fontes:", "As imagens deste vídeo são ilustrações geradas por IA. As pessoas mostradas não são reais.", "#Japão #Inverno #Casa",
    ),
    fr=(
        "Chauffage allumé, maison froide ? Au Japon, une météo du dedans",
        "Le thermostat indique vingt et un degrés, et vous êtes en manteau sur votre canapé. D'où vient le froid ?",
        "Au Japon, un site météo publie une prévision pour un lieu qu'aucune carte ne montre : l'intérieur des maisons. Pip, un petit globe en feutre, la suit jusqu'à une table chaude, une petite pièce près du bain, et trois élèves qui ont réchauffé une salle de classe glaciale. Puis une famille du Michigan fait la météo de sa propre maison, avec un thermomètre bon marché.",
        "À essayer ce soir :",
        ["Promenez un thermomètre dans la maison, une heure par pièce.", "Dessinez la maison et notez les endroits les plus froids.", "Passez une main mouillée autour de la fenêtre pour sentir où l'air entre.", "Posez une serviette roulée au bas de la porte, et tirez les rideaux à la tombée du jour.", "Chauffez la salle de bains avant le bain d'une personne âgée, et demandez-lui de prévenir avant d'entrer."],
        "Gardez le chauffage d'appoint à un mètre de tout ce qui peut brûler, branchez-le directement au mur, et éteignez-le avant que quelqu'un s'endorme. Cette vidéo est une information générale, pas un avis médical. Si votre cœur ou votre tension vous inquiète, parlez des bains chauds à votre médecin.",
        "Quelle pièce était la plus froide chez vous ? Dites-le à Pip.",
        "Chapitres :", ["Vingt et un degrés et les pieds froids", "Demain, à l'intérieur", "La table chaude", "La pièce où personne ne s'assoit", "Le lieu le plus froid, les maisons les plus chaudes", "Trois élèves et une classe froide", "La météo d'une seule maison", "Ce qu'une serviette ne répare pas"],
        "Sources :", "Les images de cette vidéo sont des illustrations générées par IA. Les personnes montrées ne sont pas réelles.", "#Japon #Hiver #Maison",
    ),
    de=(
        "Heizung an, Haus trotzdem kalt? Japans Wettervorhersage für drinnen",
        "Das Thermostat zeigt einundzwanzig Grad, und du sitzt im Mantel auf deinem eigenen Sofa. Woher kommt die Kälte?",
        "In Japan veröffentlicht eine Wetterseite eine Vorhersage für einen Ort, den keine Karte zeigt: das Innere der Häuser. Pip, ein kleiner Globus aus Filz, folgt ihr zu einem warmen Tisch, in einen kleinen Raum neben dem Bad und zu drei Schülern, die ein eiskaltes Klassenzimmer wärmer machten. Dann macht eine Familie in Michigan die Vorhersage für ihr eigenes Haus, mit einem billigen Thermometer.",
        "Probier es heute Abend:",
        ["Trag ein Thermometer durchs Haus, eine Stunde pro Raum.", "Zeichne das Haus und markiere die kältesten Stellen.", "Führ eine nasse Hand um den Fensterrahmen und spür, wo Luft hereinzieht.", "Leg ein gerolltes Handtuch unten an die Tür und zieh die Vorhänge in der Dämmerung zu.", "Wärme das Bad vor, bevor ein älterer Mensch badet, und bitte ihn, vorher Bescheid zu sagen."],
        "Halte ein tragbares Heizgerät einen Meter von allem Brennbaren fern, steck es direkt in die Wandsteckdose und schalte es aus, bevor jemand schläft. Dieses Video bietet allgemeine Informationen, keinen medizinischen Rat. Wenn dir Herz oder Blutdruck Sorgen machen, frag deinen Arzt nach heißen Bädern.",
        "Welcher Raum war bei dir der kälteste? Schreib es Pip.",
        "Kapitel:", ["Einundzwanzig Grad und kalte Füße", "Morgen, drinnen", "Der warme Tisch", "Der Raum, in dem niemand sitzt", "Der kälteste Ort, die wärmsten Häuser", "Drei Schüler und ein kaltes Klassenzimmer", "Eine Vorhersage für ein Haus", "Was ein Handtuch nicht richten kann"],
        "Quellen:", "Die Bilder in diesem Video sind KI-generierte Illustrationen. Die gezeigten Menschen sind keine echten Personen.", "#Japan #Winter #Zuhause",
    ),
    ja=(
        "暖房をつけても寒い家へ。日本には「家の中の天気予報」がある",
        "設定は二十一度なのに、自分の家のソファでコートを着ている。その寒さは、どこから来るのでしょう？",
        "日本の天気サイトは、どの天気図にも載らない場所、家の中の寒さを予報しています。フェルトの小さな地球儀ピップが、こたつ、お風呂の隣の小さな部屋、そして凍える教室を暖かくした三人の高校生を訪ねます。それからミシガンの一家が、安い温度計一つで、自分の家の予報を作ります。",
        "今夜試すなら：",
        ["温度計を持って家をめぐり、一部屋に一時間ずつ置く。", "家の絵をかき、いちばん寒い場所に印をつける。", "ぬらした手で窓枠をなぞり、すきま風を探す。", "丸めたタオルを扉の下に置き、日暮れにカーテンを閉める。", "年配の人が入る前に浴室を暖め、入る前にひと声かけてもらう。"],
        "持ち運べるヒーターは燃えるものから一メートル離し、壁のコンセントに直接つなぎ、誰かが眠る前に消してください。この動画は一般的な情報で、医療の助言ではありません。心臓や血圧が気になる方は、熱いお風呂について医師に相談してください。",
        "あなたの家でいちばん寒かったのはどの部屋ですか？ピップに教えてください。",
        "チャプター：", ["二十一度なのに冷たい足", "明日の、家の中", "暖かいテーブル", "誰も座らない部屋", "いちばん寒い土地の、いちばん暖かい家", "三人の生徒と寒い教室", "一軒の家のための予報", "タオルでは直せないこと"],
        "出典：", "この動画の映像はAIで作成したイメージです。登場する人物は実在しません。", "#日本 #寒さ対策 #冬の暮らし",
    ),
    ko=(
        "난방을 켜도 추운 집? 일본은 집 안 날씨를 예보합니다",
        "온도 조절기는 이십일 도인데, 내 집 소파에서 외투를 입고 있습니다. 추위는 어디서 오는 걸까요?",
        "일본의 한 날씨 사이트는 어떤 일기도에도 없는 곳, 집 안의 추위를 예보합니다. 펠트로 만든 작은 지구본 핍이 따뜻한 탁자, 욕실 옆 작은 방, 그리고 얼어붙던 교실을 데운 세 학생을 찾아갑니다. 그리고 미시간의 한 가족이 값싼 온도계 하나로 자기 집의 예보를 만듭니다.",
        "오늘 밤 해 보기:",
        ["온도계를 들고 집을 돌며 방마다 한 시간씩 둡니다.", "집을 그리고 가장 추운 곳을 표시합니다.", "젖은 손으로 창틀을 따라가며 바람이 새는 곳을 찾습니다.", "돌돌 만 수건을 문 아래에 두고, 해 질 녘에 커튼을 칩니다.", "어르신이 목욕하기 전에 욕실을 데우고, 들어가기 전에 말해 달라고 합니다."],
        "이동식 히터는 탈 수 있는 것에서 일 미터 떨어뜨리고, 벽 콘센트에 바로 꽂고, 누구든 잠들기 전에 끄세요. 이 영상은 일반 정보이며 의료 조언이 아닙니다. 심장이나 혈압이 걱정된다면 뜨거운 목욕에 대해 의사에게 물어보세요.",
        "당신의 집에서 가장 추운 방은 어디였나요? 핍에게 알려 주세요.",
        "챕터:", ["이십일 도인데 시린 발", "내일, 집 안", "따뜻한 탁자", "아무도 앉지 않는 방", "가장 추운 곳, 가장 따뜻한 집", "세 학생과 추운 교실", "한 집을 위한 예보", "수건으로 고칠 수 없는 것"],
        "출처:", "이 영상의 그림은 AI로 만든 이미지입니다. 등장하는 사람들은 실존 인물이 아닙니다.", "#일본 #겨울 #난방",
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
