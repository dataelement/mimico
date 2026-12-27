// Presentation only. The database retains the original program, API and data.
// These signatures identify a particular shipping revision, not a trust boundary.
// All pages, including a match, must still run inside the same opaque sandbox.
const revisions = new Map([
  ["media", [9738, 2312501576, 913436648]],
  ["portfolio", [10301, 1353017905, 792160849]],
  ["solar", [10479, 632390206, 1408057982]],
]);
const originalMedia = [9531, 1355601344, 791448256];

export function isOriginalExample(name, html) {
  const revision =
    name === "media" && html?.length === originalMedia[0]
      ? originalMedia
      : revisions.get(name);
  if (!revision || typeof html !== "string" || html.length !== revision[0])
    return false;
  let a = 0,
    b = 0;
  for (let i = 0; i < html.length; i++) {
    a = (Math.imul(a, 31) + html.charCodeAt(i)) >>> 0;
    b = (Math.imul(b, 65599) + html.charCodeAt(i)) >>> 0;
  }
  return a === revision[1] && b === revision[2];
}

// Keep language order identical for summaries, interface copy and seed data.
const languages = ["en", "ja", "es", "fr"];
const metadata = {
  media: {
    title: [
      "Tech newsroom",
      "テック編集室",
      "Redacción de tecnología",
      "Rédaction tech",
      "科技号编辑室",
    ],
    description: [
      "Publish a simulated post, move time forward and see how many people read and responded to each piece.",
      "模擬記事をローカルに投稿し、時間を進めて各記事の閲覧数や読者の反応を確認します。",
      "Publica en una cuenta simulada, adelanta el reloj y consulta las lecturas y reacciones de cada artículo.",
      "Publiez un article en simulation, avancez dans le temps et consultez les lectures et les réactions à chaque article.",
      "在本地发布模拟稿件，推进观察时间，查看每篇内容的阅读量与读者反馈。",
    ],
    goal: [
      "Run a simulated tech account. Publish a short post for a general audience, wait for the first round of feedback, compare engagement rates with older posts and suggest the next topic.",
      "架空のテック系アカウントで一般向けの短い記事を投稿してください。最初の読者の反応を待ち、過去の記事とエンゲージメント率を比べて次のテーマを提案してください。",
      "Gestiona una cuenta de tecnología simulada. Publica un artículo breve para el público general, espera las primeras reacciones, compara la tasa de interacción con la de artículos anteriores y propón el siguiente tema.",
      "Gérez un compte tech fictif. Publiez un court article grand public, attendez les premières réactions, comparez son taux d’engagement à celui des articles précédents et proposez le prochain sujet.",
      "运营一个模拟科技账号，发布一篇面向大众的短文，等待一轮读者反馈，以互动率比较新旧作品并提出下一篇选题。",
    ],
    api: [
      'Send {} or {"op":"report"} for simulated posts and metrics. {"op":"publish","title":"Title","body":"Text","key":"unique post ID"} publishes locally. Reuse key to avoid duplicates. {"op":"advance"} advances 6 hours and generates feedback. Pending posts have reads = null. Engagement rate = (likes + comments) / reads.',
      '{} または {"op":"report"} で模擬記事と指標を取得。{"op":"publish","title":"題名","body":"本文","key":"投稿ごとの一意なID"} で模擬投稿。同じ key で重複を防止。{"op":"advance"} で6時間進めて反応を生成。集計前は reads = null。エンゲージメント率 =（いいね数 + コメント数）/ 閲覧数。',
      '{} o {"op":"report"} devuelve artículos e indicadores simulados. {"op":"publish","title":"Título","body":"Texto","key":"ID único"} publica en la simulación. Reutiliza key para evitar duplicados. {"op":"advance"} adelanta 6 horas y genera reacciones. Sin datos, reads = null. Tasa de interacción = (me gusta + comentarios) / lecturas.',
      '{} ou {"op":"report"} renvoie les articles et indicateurs simulés. {"op":"publish","title":"Titre","body":"Texte","key":"ID unique"} simule une publication. Réutilisez key pour éviter les doublons. {"op":"advance"} avance de 6 heures et génère les réactions. Avant le relevé, reads = null. Taux d’engagement = (mentions J’aime + commentaires) / lectures.',
      '传 {} 或 {"op":"report"} 获取模拟稿件与指标。{"op":"publish","title":"标题","body":"正文","key":"本次发布唯一标识"} 模拟发稿，可复用 key 防重复。{"op":"advance"} 推进模拟时间 6 小时并生成读者反馈。未出数的稿件 reads 为 null，互动率按（赞+评论）/ 阅读计算。',
    ],
  },
  portfolio: {
    title: [
      "Portfolio replay",
      "ポートフォリオ比較",
      "Simulador de cartera",
      "Simulation de portefeuille",
      "组合收益回放",
    ],
    description: [
      "Adjust the mix of stocks and bonds. Compare portfolio value and drawdowns against a fixed benchmark.",
      "株式と債券の比率を調整し、資産価値の推移と下落率を固定ベンチマークと比較します。",
      "Ajusta la proporción de acciones y bonos. Compara el valor de la cartera y sus caídas con una referencia fija.",
      "Ajustez la part des actions et des obligations. Comparez la valeur du portefeuille et ses baisses à un indice fixe.",
      "调整权益与债券占比，对照固定基准观察净值曲线和回撤变化。",
    ],
    goal: [
      "Replay two stock and bond allocations using the same simulated prices. Compare cumulative return and maximum drawdown over 90 days, choose the more stable mix and explain the trade-off.",
      "同じ模擬相場で株式と債券の配分を2通り試してください。90日間の累積リターンと最大ドローダウンを比較し、値動きが安定した配分を選んで、その代償を説明してください。",
      "Prueba dos combinaciones de acciones y bonos con los mismos precios simulados. Compara la rentabilidad acumulada y la caída máxima en 90 días, elige la combinación más estable y explica qué se sacrifica.",
      "Testez deux répartitions entre actions et obligations sur les mêmes cours simulés. Comparez le rendement cumulé et la baisse maximale sur 90 jours, choisissez la répartition la plus stable et expliquez le compromis.",
      "用同一组模拟行情回放两种股债配置，比较 90 日累计收益和最大回撤，选择波动更可控的组合并说明代价。",
    ],
    api: [
      '{} returns the saved portfolio. {"op":"preview","equity":40} previews 40% stocks. {"op":"rebalance","equity":40} saves it. equity is an integer from 0 to 100. The rest is bonds. Daily rebalancing over 90 simulated days, without fees. Each curve item is [portfolio value, 60/40 benchmark value]. return_pct is cumulative return and drawdown_pct is maximum drawdown, both in percent.',
      '{} で保存した配分を取得。{"op":"preview","equity":40} で株式40%を試算し、{"op":"rebalance","equity":40} で保存。equity は0〜100の整数で残りは債券。模擬期間90日、毎日リバランス、手数料なし。curve の各要素は [資産価値, 60/40ベンチマークの価値]。return_pct は累積リターン、drawdown_pct は最大ドローダウン（いずれも%）。',
      '{} devuelve la cartera guardada. {"op":"preview","equity":40} simula un 40 % en acciones y {"op":"rebalance","equity":40} lo guarda. equity es un entero de 0 a 100. El resto son bonos. Reequilibrio diario durante 90 días simulados, sin comisiones. Cada elemento de curve es [valor de la cartera, valor de referencia 60/40]. return_pct es la rentabilidad acumulada y drawdown_pct la caída máxima, en porcentaje.',
      '{} renvoie le portefeuille enregistré. {"op":"preview","equity":40} simule 40 % d’actions et {"op":"rebalance","equity":40} enregistre la répartition. equity est un entier de 0 à 100. Le reste est en obligations. Rééquilibrage quotidien sur 90 jours simulés, sans frais. Chaque élément de curve contient [valeur du portefeuille, valeur de l’indice 60/40]. return_pct indique le rendement cumulé et drawdown_pct la baisse maximale, en pourcentage.',
      '传 {} 查看已保存组合。{"op":"preview","equity":40} 试算 40% 权益配置，{"op":"rebalance","equity":40} 保存配置。equity 为 0 到 100 整数，余下为债券，按日再平衡，90 个模拟日，不含费用。curve 每项为 [组合净值,60/40 基准净值]，return_pct 为累计收益率百分数，drawdown_pct 为最大回撤百分数。',
    ],
  },
  solar: {
    title: [
      "Home solar & storage",
      "家庭の太陽光発電と蓄電",
      "Energía solar en casa",
      "Solaire et batterie à domicile",
      "家庭光储分析",
    ],
    description: [
      "Explore hourly solar generation and demand. See how battery size affects energy independence and electricity costs.",
      "発電量と消費量を1時間ごとに確認し、蓄電池の容量が電力自給率と電気代に与える影響を試算します。",
      "Consulta la generación y el consumo por hora. Descubre cómo la capacidad de la batería influye en la autonomía y el coste eléctrico.",
      "Suivez la production solaire et la consommation heure par heure. Mesurez l’effet de la batterie sur l’autonomie et la facture.",
      "逐小时查看太阳能供需，模拟储能容量变化对自给率和购电成本的影响。",
    ],
    goal: [
      "Analyze one simulated day of household solar generation and demand. Compare no battery, 4 kWh and 8 kWh of storage to find a setup that reduces evening grid purchases.",
      "家庭の1日分の模擬発電量と消費量を分析してください。蓄電池なし、4 kWh、8 kWhの3通りを比較し、夜間の買電量を抑える構成を見つけてください。",
      "Analiza un día simulado de generación solar y consumo doméstico. Compara el hogar sin batería y con baterías de 4 y 8 kWh para reducir la compra de electricidad por la tarde y la noche.",
      "Analysez une journée simulée de production solaire et de consommation domestique. Comparez les scénarios sans batterie, avec 4 kWh et avec 8 kWh pour réduire les achats d’électricité le soir.",
      "分析家庭一天的模拟光伏发电与用电数据，比较无电池、4 kWh 和 8 kWh 储能方案，找出降低晚间购电量的有效配置。",
    ],
    api: [
      '{} returns the saved setup. {"op":"preview","capacity":4} previews it and {"op":"configure","capacity":4} saves it. capacity is a whole number from 0 to 16 kWh. Each hourly entry in rows has pv, load, grid, export, stored and hour. grid is electricity purchased, cost is the simulated bill and evening_grid covers purchases from 18:00 to midnight.',
      '{} で保存した設定を取得。{"op":"preview","capacity":4} で試算し、{"op":"configure","capacity":4} で保存。capacity は0〜16の整数（kWh）。rows は毎時の pv、load、grid、export、stored、hour を含みます。grid は買電量、cost は模擬電気代、evening_grid は18時から24時までの買電量です。',
      '{} devuelve la configuración guardada. {"op":"preview","capacity":4} la simula y {"op":"configure","capacity":4} la guarda. capacity es un entero de 0 a 16 kWh. rows incluye pv, load, grid, export, stored y hour por hora. grid es la energía comprada, cost el importe simulado y evening_grid la compra de 18:00 a medianoche.',
      '{} renvoie les réglages enregistrés. {"op":"preview","capacity":4} les simule et {"op":"configure","capacity":4} les enregistre. capacity est un entier de 0 à 16 kWh. rows contient pv, load, grid, export, stored et hour pour chaque heure. grid indique les achats d’électricité, cost la facture simulée et evening_grid les achats de 18 h à minuit.',
      '传 {} 查看已保存方案，{"op":"preview","capacity":4} 试算、{"op":"configure","capacity":4} 保存。capacity 为 0 到 16 整数，单位 kWh。rows 含每小时 pv、load、grid、export、stored、hour。grid 为购电量，cost 为模拟电费，evening_grid 为 18:00 至 24:00 的购电量。',
    ],
  },
};

// Only translate a complete, unchanged source. A reused id alone must never
// replace the goal or the API a user supplied in their own example.
export function exampleText(id, lang = "en", sourceSpec) {
  if (!revisions.has(id) || !sourceSpec) return null;
  if (Object.hasOwn(sourceSpec, "id") && sourceSpec.id !== id) return null;
  const fields = Object.entries(metadata[id]);
  for (const [key, values] of fields) {
    if (!Object.hasOwn(sourceSpec, key) || sourceSpec[key] !== values[4])
      return null;
  }
  const index = lang === "zh" ? 4 : Math.max(0, languages.indexOf(lang));
  return Object.fromEntries(
    fields.map(([key, values]) => [key, values[index]]),
  );
}

// Literal interface strings in the original markup and script. Spaces on
// script fragments belong to the translation (Japanese often omits them).
const labels = {
  "读取中…": ["Loading…", "読み込み中…", "Cargando…", "Chargement…"],
  "计算中…": ["Calculating…", "計算中…", "Calculando…", "Calcul en cours…"],
  "本地模拟 · 不会对外发布": [
    "Local simulation · Nothing goes online",
    "ローカルでの模擬投稿 · 外部公開なし",
    "Simulación local · No se publica en internet",
    "Simulation locale · Aucune diffusion en ligne",
  ],
  "推进 6 小时": [
    "Advance 6 h",
    "6時間進める",
    "Avanzar 6 h",
    "Avancer de 6 h",
  ],
  "＋ 写稿": ["＋ Write", "＋ 記事を書く", "＋ Redactar", "＋ Écrire"],
  累计阅读: ["Total reads", "総閲覧数", "Lecturas", "Lectures"],
  赞与评论: [
    "Likes & comments",
    "いいね・コメント",
    "Me gusta y comentarios",
    "J’aime et commentaires",
  ],
  互动率: ["Engagement", "反応率", "Interacción", "Engagement"],
  作品记录: ["Posts", "投稿一覧", "Artículos", "Articles"],
  "标题 · 点开查看读者反馈": [
    "Title · Open to see feedback",
    "タイトル · 選択して反応を表示",
    "Título · Abre para ver reacciones",
    "Titre · Ouvrir pour lire les réactions",
  ],
  阅读: ["Reads", "閲覧数", "Lecturas", "Lectures"],
  "模拟数据 · 数据按 6 小时更新，待出数作品不计入互动率。读者留言由预设样本生成。":
    [
      "Simulated data updates every 6 hours. Engagement excludes posts awaiting their first results. Reader comments come from a sample set.",
      "模擬データは6時間ごとに更新されます。集計前の投稿は反応率に含めません。読者のコメントはサンプルから選ばれます。",
      "Los datos simulados se actualizan cada 6 horas. La tasa de interacción excluye los artículos sin datos. Los comentarios proceden de una muestra.",
      "Les données simulées sont actualisées toutes les 6 heures. Le taux d’engagement exclut les articles sans résultats. Les commentaires proviennent d’un échantillon.",
    ],
  模拟发稿: [
    "Simulate a post",
    "模擬投稿",
    "Simular publicación",
    "Simuler une publication",
  ],
  仅保存到当前应用: [
    "Saved in this app only",
    "このアプリ内だけに保存",
    "Solo se guarda en esta aplicación",
    "Enregistré dans cette application uniquement",
  ],
  标题: ["Title", "タイトル", "Título", "Titre"],
  给作品起个标题: [
    "Give your post a title",
    "記事のタイトルを入力",
    "Ponle un título al artículo",
    "Donnez un titre à l’article",
  ],
  正文: ["Post", "本文", "Texto", "Texte"],
  "写一条科技短讯…": [
    "Write a short tech story…",
    "短いテックニュースを書く…",
    "Escribe una noticia breve de tecnología…",
    "Rédigez une brève sur la tech…",
  ],
  取消: ["Cancel", "キャンセル", "Cancelar", "Annuler"],
  发布到模拟账号: [
    "Publish in simulation",
    "模擬アカウントに投稿",
    "Publicar en la simulación",
    "Publier dans la simulation",
  ],
  返回: ["Back", "戻る", "Volver", "Retour"],
  " 小时前": [" h ago", "時間前", " h atrás", " h plus tôt"],
  等待模拟反馈: [
    "Waiting for simulated feedback",
    "模擬コメントを待っています",
    "Esperando reacciones simuladas",
    "En attente de réactions simulées",
  ],
  " 赞 · ": [
    " likes · ",
    " 件のいいね · ",
    " me gusta · ",
    " mentions J’aime · ",
  ],
  " 评论 · 留言摘录": [
    " comments · Reader excerpt",
    " 件のコメント · 抜粋",
    " comentarios · Extracto",
    " commentaires · Extrait",
  ],
  "推进 6 小时后查看第一轮反馈。": [
    "Advance 6 hours to see the first reactions.",
    "6時間進めると最初の反応が表示されます。",
    "Avanza 6 horas para ver las primeras reacciones.",
    "Avancez de 6 heures pour voir les premières réactions.",
  ],
  "本地模拟 · 已运行 ": [
    "Local simulation · ",
    "ローカルシミュレーション · ",
    "Simulación local · ",
    "Simulation locale · ",
  ],
  " 小时": [" h elapsed", "時間経過", " h transcurridas", " h écoulées"],
  "作品记录 · ": ["Posts · ", "投稿一覧 · ", "Artículos · ", "Articles · "],
  待出数: ["Pending", "集計待ち", "En espera", "En attente"],
  读者反馈已更新: [
    "Reader feedback updated",
    "読者の反応を更新しました",
    "Reacciones actualizadas",
    "Réactions actualisées",
  ],
  "已发布 · 推进时间后查看反馈": [
    "Published · Advance time for feedback",
    "投稿済み · 時間を進めて反応を確認",
    "Publicado · Avanza para ver reacciones",
    "Publié · Avancez pour voir les réactions",
  ],

  "90 日模拟行情 · 本金 100,000 元": [
    "90 simulated days · Starting capital CNY 100,000",
    "90日間の模擬相場 · 元本100,000人民元",
    "90 días simulados · Capital inicial de 100 000 CNY",
    "90 jours simulés · Capital initial de 100 000 CNY",
  ],
  累计收益: [
    "Total return",
    "累積リターン",
    "Rentabilidad total",
    "Rendement total",
  ],
  最大回撤: ["Max drawdown", "最大下落率", "Caída máxima", "Baisse maximale"],
  基准收益: [
    "Benchmark return",
    "基準リターン",
    "Rentabilidad de referencia",
    "Rendement de l’indice",
  ],
  净值走势: [
    "Portfolio value",
    "資産価値の推移",
    "Valor de la cartera",
    "Valeur du portefeuille",
  ],
  当前组合: ["Portfolio", "現在の配分", "Cartera", "Portefeuille"],
  "股债 60/40": [
    "60/40 stocks/bonds",
    "株式・債券 60/40",
    "Acciones/bonos 60/40",
    "Actions/obligations 60/40",
  ],
  "90 日组合与基准的模拟净值曲线": [
    "Simulated portfolio and benchmark values over 90 days",
    "90日間のポートフォリオとベンチマークの模擬推移",
    "Valor simulado de la cartera y de la referencia en 90 días",
    "Valeurs simulées du portefeuille et de l’indice sur 90 jours",
  ],
  权益比例: [
    "Stock allocation",
    "株式比率",
    "Porcentaje en acciones",
    "Part des actions",
  ],
  保存组合: [
    "Save portfolio",
    "配分を保存",
    "Guardar cartera",
    "Enregistrer le portefeuille",
  ],
  "合成行情 · 每日再平衡，未计手续费。拖动滑块试算权重，结果仅供演示。": [
    "Synthetic prices. Daily rebalancing, no fees. Drag the slider to try a different mix. For illustration only.",
    "模擬相場を使用し、手数料なしで毎日リバランスします。スライダーで配分を試せます。結果はデモ用です。",
    "Precios simulados. Reequilibrio diario, sin comisiones. Mueve el control para probar otras proporciones. Solo para demostración.",
    "Cours simulés. Rééquilibrage quotidien sans frais. Déplacez le curseur pour tester une répartition. Démonstration uniquement.",
  ],
  "第 ": ["Day ", "", "Día ", "Jour "],
  " 日 · 组合 ": [
    " · Portfolio ",
    "日目 · 資産 ",
    " · Cartera ",
    " · Portefeuille ",
  ],
  " / 基准 ": [" / Benchmark ", " / 基準 ", " / Referencia ", " / Indice "],
  "已存权益 ": [
    "Saved stocks: ",
    "保存済みの株式比率 ",
    "Acciones guardadas: ",
    "Part enregistrée en actions : ",
  ],
  近期股债配置: [
    "Recent stock/bond mixes",
    "最近の株式・債券配分",
    "Últimas proporciones de acciones/bonos",
    "Répartitions actions/obligations récentes",
  ],
  "权益 ": ["Stocks ", "株式 ", "Acciones ", "Actions "],
  "% · 债券 ": ["% · Bonds ", "% · 債券 ", "% · Bonos ", "% · Obligations "],
  配置已保存: [
    "Allocation saved",
    "配分を保存しました",
    "Distribución guardada",
    "Répartition enregistrée",
  ],
  "试算中 · 未保存": [
    "Preview · Not saved",
    "試算 · 未保存",
    "Vista previa · Sin guardar",
    "Aperçu · Non enregistré",
  ],

  "模拟晴天 · 电价 0.60 元 / kWh": [
    "Simulated sunny day · CNY 0.60/kWh",
    "晴天を想定 · 0.60人民元/kWh",
    "Día soleado simulado · 0,60 CNY/kWh",
    "Journée ensoleillée simulée · 0,60 CNY/kWh",
  ],
  用电自给率: ["Self-sufficiency", "電力自給率", "Autonomía", "Autonomie"],
  "晚间购电 kWh": [
    "Evening imports (kWh)",
    "夜間買電量 (kWh)",
    "Compra nocturna (kWh)",
    "Achats du soir (kWh)",
  ],
  日电费: ["Daily cost", "1日の電気代", "Coste diario", "Coût par jour"],
  逐小时供需: [
    "Hourly supply and demand",
    "1時間ごとの需給",
    "Oferta y demanda por hora",
    "Production et demande par heure",
  ],
  光伏发电: [
    "Solar output",
    "太陽光発電",
    "Generación solar",
    "Production solaire",
  ],
  家庭用电: ["Home use", "家庭の消費電力", "Consumo doméstico", "Consommation"],
  "24 小时模拟光伏发电量和家庭用电量": [
    "Simulated solar generation and home use over 24 hours",
    "24時間の太陽光発電量と家庭の消費量のシミュレーション",
    "Generación solar y consumo doméstico simulados en 24 horas",
    "Production solaire et consommation simulées sur 24 heures",
  ],
  无电池: ["No battery", "蓄電池なし", "Sin batería", "Sans batterie"],
  储能容量: [
    "Battery capacity",
    "蓄電容量",
    "Capacidad de la batería",
    "Capacité de la batterie",
  ],
  保存方案: ["Save setup", "設定を保存", "Guardar ajustes", "Enregistrer"],
  "模拟数据 · 零时空电池，优先自用，余电充电。忽略损耗与上网收入，晚间为 18–24 时。":
    [
      "Simulation starts at midnight with an empty battery. Solar power supplies the home first, then charges the battery. Losses and export revenue are excluded. Evening runs from 18:00 to midnight.",
      "午前0時に空の蓄電池で開始。発電分を優先して使い、余りを充電します。損失と売電収入は含みません。夜間は18〜24時です。",
      "Simulación con batería vacía a medianoche. La energía solar se consume primero en casa y el excedente carga la batería. Se omiten pérdidas e ingresos por venta. Horario nocturno de 18:00 a 24:00.",
      "Simulation avec batterie vide à minuit. La maison utilise d’abord la production solaire, puis le surplus charge la batterie. Pertes et revenus de revente exclus. Le soir s’étend de 18 h à minuit.",
    ],
  时: ["h", "時", " h", " h"],
  ":00 · 发电 ": [
    ":00 · Solar ",
    ":00 · 発電 ",
    ":00 · Solar ",
    ":00 · Production ",
  ],
  " / 用电 ": [" / Use ", " / 消費 ", " / Consumo ", " / Consommation "],
  " / 储能 ": [" / Stored ", " / 蓄電 ", " / Reserva ", " / Stock "],
  "发电 ": ["Solar ", "発電 ", "Generación ", "Production "],
  " kWh · 购电 ": [
    " kWh · Grid ",
    " kWh · 買電 ",
    " kWh · Compra ",
    " kWh · Achats ",
  ],
  " kWh · 较无电池节省 ": [
    " kWh · Savings vs. no battery ",
    " kWh · 蓄電池なしと比べた節約額 ",
    " kWh · Ahorro frente a no usar batería ",
    " kWh · Économie par rapport au scénario sans batterie ",
  ],
  " 元": [" CNY", " 人民元", " CNY", " CNY"],
  "储能容量 ": ["Battery ", "蓄電容量 ", "Batería ", "Batterie "],
  "已保存 · ": ["Saved · ", "保存済み · ", "Guardado · ", "Enregistré · "],
  "试算中 · 已存 ": [
    "Preview · Saved ",
    "試算 · 保存済み ",
    "Vista previa · Guardado ",
    "Aperçu · Réglage enregistré ",
  ],
};

// The first four articles have fixed IDs. The optional workflow post has
// a fixed publication key. In each case both original strings must match.
const articles = [
  [
    [
      "为什么卫星照片里没有星星？",
      "相机曝光时间决定了画面亮度。为拍清被阳光照亮的地球，相机需要短曝光，暗星很难在照片中留下痕迹。",
    ],
    [
      "Why are there no stars in satellite photos?",
      "Exposure time affects image brightness. To capture Earth in bright sunlight, the camera uses a short exposure. Faint stars barely register.",
    ],
    [
      "衛星写真に星が写らないのはなぜ？",
      "写真の明るさは露光時間によって変わります。太陽に照らされた地球を鮮明に写すには露光時間を短くするので、暗い星はほとんど写りません。",
    ],
    [
      "¿Por qué no hay estrellas en las fotos de satélite?",
      "La exposición determina el brillo de la imagen. Para captar la Tierra iluminada por el sol hace falta una exposición corta, insuficiente para distinguir estrellas débiles.",
    ],
    [
      "Pourquoi les étoiles sont-elles absentes des photos satellites ?",
      "La durée d’exposition joue sur la luminosité. Pour photographier la Terre en plein soleil, il faut une exposition courte. Les étoiles peu lumineuses sont alors presque invisibles.",
    ],
  ],
  [
    [
      "给旧手机一次新任务",
      "把它接上电源并固定在窗边，用延时摄影记录植物一天的变化。记得关闭不必要的网络连接。",
    ],
    [
      "A new job for an old phone",
      "Plug it in and mount it by a window. Record a time-lapse of a plant over a day. Remember to turn off any network connections you don’t need.",
    ],
    [
      "古いスマホに新しい役割を",
      "電源につないで窓際に固定し、植物の1日の変化をタイムラプスで撮影してみましょう。不要なネットワーク接続はオフにしましょう。",
    ],
    [
      "Una nueva tarea para un móvil viejo",
      "Enchúfalo y fíjalo junto a una ventana. Graba a cámara rápida los cambios de una planta durante el día. Desactiva las conexiones de red innecesarias.",
    ],
    [
      "Une seconde vie pour un vieux téléphone",
      "Branchez-le et fixez-le près d’une fenêtre. Filmez une plante en accéléré pendant la journée. Pensez à désactiver les connexions réseau inutiles.",
    ],
  ],
  [
    [
      "一度电能让电脑运行多久？",
      "一度电就是 1000 瓦时。平均功率 50 瓦的设备，在不考虑损耗的情况下可以运行 20 小时。",
    ],
    [
      "How long can a computer run on 1 kWh?",
      "One kilowatt-hour is 1,000 watt-hours. A device drawing 50 watts on average could run for 20 hours, ignoring losses.",
    ],
    [
      "1 kWhでパソコンを何時間使える？",
      "1 kWhは1,000 Whです。平均消費電力が50 Wの機器なら、損失を無視すると20時間使えます。",
    ],
    [
      "¿Cuánto dura un ordenador con 1 kWh?",
      "Un kilovatio hora son 1000 vatios hora. Un aparato de 50 vatios de potencia media podría funcionar 20 horas sin contar pérdidas.",
    ],
    [
      "Combien de temps un ordinateur fonctionne-t-il avec 1 kWh ?",
      "Un kilowattheure équivaut à 1 000 wattheures. Un appareil consommant 50 watts en moyenne pourrait fonctionner 20 heures, hors pertes.",
    ],
  ],
  [
    [
      "让路由器少穿一堵墙",
      "将路由器放到走廊的开放区域，比较调整前后的信号强度和实际下载速度。",
    ],
    [
      "One less wall for your Wi-Fi signal",
      "Move your router to an open spot in the hallway. Compare signal strength and actual download speeds before and after.",
    ],
    [
      "Wi-Fiの電波を遮る壁を一枚減らそう",
      "ルーターを廊下の開けた場所に置き、移動前後の電波の強さと実際のダウンロード速度を比較してみましょう。",
    ],
    [
      "Una pared menos para la señal wifi",
      "Mueve el router a un espacio despejado del pasillo. Compara la intensidad de la señal y la velocidad real de descarga antes y después.",
    ],
    [
      "Un mur de moins à traverser pour le Wi-Fi",
      "Placez le routeur dans un espace dégagé du couloir. Comparez la puissance du signal et la vitesse réelle de téléchargement avant et après.",
    ],
  ],
  [
    [
      "调低屏幕亮度，真的能省电吗？",
      "把屏幕亮度从最高降到一半，可以减少显示部分的耗电。续航能增加多少，还受面板类型和应用负载影响。试着固定视频和音量，比较两档亮度下半小时的耗电量。",
    ],
    [
      "Does dimming your screen really save power?",
      "Reducing brightness from full to half cuts the power your display uses. The effect on battery life depends on the panel and what your apps are doing. Play the same video at the same volume for 30 minutes at each brightness and compare battery use.",
    ],
    [
      "画面を暗くすると本当に節電できる？",
      "画面の明るさを最大から半分に下げると、表示に使う電力が減ります。電池の持ちはパネルの種類やアプリの負荷にも左右されます。同じ動画を同じ音量で、明るさを変えて30分ずつ再生し、消費電力を比べてみましょう。",
    ],
    [
      "¿Bajar el brillo de la pantalla ahorra energía?",
      "Bajar el brillo del máximo a la mitad reduce el consumo de la pantalla. La autonomía también depende del tipo de panel y de las aplicaciones. Reproduce el mismo vídeo al mismo volumen durante media hora con cada nivel de brillo y compara el consumo.",
    ],
    [
      "Réduire la luminosité de l’écran économise-t-il de l’énergie ?",
      "Passer de la luminosité maximale à 50 % réduit la consommation de l’écran. L’autonomie dépend aussi du type de dalle et des applications. Lisez la même vidéo au même volume pendant une demi-heure à chaque niveau de luminosité et comparez la consommation.",
    ],
  ],
];
const comments = {
  "能给个实际操作的例子吗？": [
    "Could you show a practical example?",
    "実際の例を見せてもらえますか？",
    "¿Puedes poner un ejemplo práctico?",
    "Pourriez-vous donner un exemple pratique ?",
  ],
  "想看后续的对比数据。": [
    "I’d like to see the follow-up comparison.",
    "その後の比較データも見たいです。",
    "Me gustaría ver la comparación más adelante.",
    "J’aimerais voir les résultats de la comparaison.",
  ],
  "原来背后是这个原理！": [
    "So that’s how it works!",
    "そういう仕組みだったんですね！",
    "¡Así que funciona así!",
    "Voilà donc comment ça marche !",
  ],
  "下期可以讲讲常见误区吗？": [
    "Could you cover common misconceptions next?",
    "次回はよくある誤解を取り上げてくれますか？",
    "¿Puedes hablar de errores comunes en el próximo artículo?",
    "Pourriez-vous parler des idées reçues dans le prochain article ?",
  ],
};
const errors = {
  未知操作: [
    "Unknown action",
    "不明な操作です",
    "Acción desconocida",
    "Action inconnue",
  ],
  "需要 JSON 对象": [
    "Expected a JSON object",
    "JSONオブジェクトが必要です",
    "Se requiere un objeto JSON",
    "Un objet JSON est requis",
  ],
  "title 字段应包含 1 至 64 个字符": [
    "Enter a title of 1–64 characters.",
    "タイトルは1〜64文字で入力してください。",
    "El título debe tener entre 1 y 64 caracteres.",
    "Le titre doit contenir entre 1 et 64 caractères.",
  ],
  "body 字段应包含 1 至 800 个字符": [
    "Enter 1–800 characters for the post.",
    "本文は1〜800文字で入力してください。",
    "El texto debe tener entre 1 y 800 caracteres.",
    "Le texte doit contenir entre 1 et 800 caractères.",
  ],
  "key 字段应包含 1 至 100 个字符": [
    "The post ID must be 1–100 characters.",
    "投稿IDは1〜100文字で入力してください。",
    "El ID debe tener entre 1 y 100 caracteres.",
    "L’identifiant doit contenir entre 1 et 100 caractères.",
  ],
  该发布标识已用于其他稿件: [
    "Another post already uses this ID.",
    "別の投稿でこのIDが使われています。",
    "Otro artículo ya usa este ID.",
    "Un autre article utilise déjà cet identifiant.",
  ],
  "示例最多保存 64 篇作品": [
    "This example holds up to 64 posts.",
    "このサンプルでは最大64件まで保存できます。",
    "El ejemplo admite hasta 64 artículos.",
    "Cet exemple est limité à 64 articles.",
  ],
  "权益比例必须是 0 至 100 的整数": [
    "Enter a whole number from 0 to 100 for stocks.",
    "株式比率は0〜100の整数にしてください。",
    "El porcentaje en acciones debe ser un entero de 0 a 100.",
    "La part des actions doit être un entier de 0 à 100.",
  ],
  "电池容量必须是 0 至 16 的整数": [
    "Battery capacity must be a whole number from 0 to 16.",
    "電池容量は0〜16の整数にしてください。",
    "La capacidad debe ser un entero de 0 a 16.",
    "La capacité doit être un entier de 0 à 16.",
  ],
};

// Never parse or run a board in the host. Insert only our own display
// constants in srcdoc, leaving the bridge, payloads and backend untouched.
const js = (value) => JSON.stringify(value).replaceAll("<", "\\u003c");
const escape = (s) =>
  s.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll('"', "&quot;");

function helpers(name, index) {
  const table = (data) =>
    js(Object.entries(data).map(([key, values]) => [key, values[index]]));
  let source = `
    const messages = new Map(${table(errors)});
    const localizedError = message => messages.get(message) ?? message;
    const decimal = (value, digits) => value.toLocaleString("${languages[index]}", {
      useGrouping: false,
      minimumFractionDigits: digits, maximumFractionDigits: digits
    });
  `;
  if (name === "media") {
    source += `
      const feedback = new Map(${table(comments)});
      const originals = ${js(articles.map((row) => [row[0], row[index + 1]]))};
      function displayPost(post) {
        const sample = post.key === "demo-screen-v1" ? originals[4]
          : !("key" in post) && post.id <= 4 && originals[post.id - 1];
        if (!sample || post.title !== sample[0][0] || post.body !== sample[0][1]) return post;
        return { ...post, title: sample[1][0], body: sample[1][1] };
      }
    `;
  }
  return source;
}

const layout = `
  .metrics small { display:block; overflow-wrap:anywhere; letter-spacing:normal }
  .metrics>div { display:flex; flex-direction:column; justify-content:space-between }
  .row { grid-template-columns:minmax(0,1fr) 20% 23%; gap:6px }
  .row span { min-width:0; overflow-wrap:anywhere }
  #options { flex-wrap:wrap }
  .controls>div:first-child { min-width:0 }
  @media(max-width:550px) {
    .metrics strong { font-size:clamp(14px,4.7vw,19px) }
    .metrics div { padding:0 6px }
    .row.labels { font-size:11px }
    .row { grid-template-columns:minmax(0,1fr) 21% 26% }
    #options button { padding:4px 8px }
  }
`;

/** Supply the unmodified database html, before adding the sandbox bridge. */
export function localizedExampleHtml(name, html, lang = "en") {
  if (!isOriginalExample(name, html)) return html;
  // Chromium blocks form submission before even dispatching onsubmit in a
  // sandbox without allow-forms. Adapt previously installed copies in memory.
  if (name === "media" && html.length === originalMedia[0]) {
    html = html
      .replace(
        "<button>发布到模拟账号",
        '<button type="button" id="publish">发布到模拟账号',
      )
      .replace(
        '$("form").onsubmit = async (e) => {\n      e.preventDefault();',
        `$("title").onkeydown = (e) => {
      if (e.key === "Enter" && !e.isComposing) {
        e.preventDefault();
        $("publish").click();
      }
    };
    $("publish").onclick = async () => {
      if (!$("form").reportValidity()) return;`,
      );
  }
  if (lang === "zh") return html;
  const index = Math.max(0, languages.indexOf(lang));
  const language = languages[index];
  const title = metadata[name].title;
  const translate = (s) =>
    s === title[4] ? title[index] : (labels[s]?.[index] ?? s);

  let [page, script] = html.split("<script>");
  page = page
    .replace('lang="zh-CN"', 'lang="' + language + '"')
    .replace("</style>", layout + "</style>")
    .replace(/>([^<>]+)</g, (source, text) => {
      const key = text.trim().replace(/\s+/g, " ");
      const value = translate(key);
      return key === value ? source : ">" + escape(value) + "<";
    })
    .replace(
      /(aria-label|placeholder)="([^"]+)"/g,
      (_, attr, text) => attr + '="' + escape(translate(text)) + '"',
    );

  script = script
    .replace('"zh-CN"', js(language))
    .replace('"<small>近期股债配置</small>"', () =>
      js("<small>" + escape(translate("近期股债配置")) + "</small>"),
    )
    .replace(/"([^"\r\n]*[\u4e00-\u9fff][^"\r\n]*)"/g, (_, text) =>
      js(translate(text)),
    )
    .replace(/= (error|e)\.message;/g, "= localizedError($1.message);")
    .replace(
      /([\w.]+(?:\[\d\])?|\(data\.baseline - data\.cost\)|\(\(\(likes \+ comments\) \* 100\) \/ reads\))\.toFixed\((\d)\)/g,
      "decimal($1, $2)",
    );
  if (name === "media") {
    script = script
      .replace("= post.title;", "= displayPost(post).title;")
      .replace("= post.body;", "= displayPost(post).body;")
      .replace("= p.title;", "= displayPost(p).title;")
      .replace("= post.note ||", "= feedback.get(post.note) || post.note ||");
  } else if (name === "solar") {
    script = script
      .replace('"¥" +', '"CNY " +')
      .replace(
        /\b(row\.(?:pv|load|stored)|data\.(?:pv|grid)) \+/g,
        "decimal($1, 2) +",
      );
  }
  return page + "<script>" + helpers(name, index) + script;
}
