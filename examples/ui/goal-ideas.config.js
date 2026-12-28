// Optional first-goal drafts. Keep IDs stable across locales and welcome links.
export const goalIdeas = {
  en: {
    heading: "Your first real goal",
    hint: "Pick an idea to edit or write your own goal.",
    submit: "Start this goal",
    placeholder: "What would you like Mimico to achieve?",
    ideas: [
      {
        id: "ads",
        title: "E-commerce ads",
        text: "Compare cost per order across my store’s ad campaigns over the past 14 days. Propose how to split the same budget next week and explain why. Don’t change any campaigns or spend money.",
      },
      {
        id: "classifier",
        title: "Improve an ML model",
        text: "Improve my classifier’s F1 score without slowing down inference. Report the F1 score and latency on the same validation set, explain any remaining trade-offs and leave the model ready for review. Don’t deploy it.",
      },
      {
        id: "industry",
        title: "Track industry news",
        text: "Every Monday, review AI product launches and pricing changes from the past 7 days. Pick up to 3 that matter most. Include the date, original source link, likely impact and a suggested response for each.",
      },
      {
        id: "open-source",
        title: "Maintain an open-source project",
        text: "Review the issues and pull requests opened in my repository over the past 7 days. Pick the 3 most urgent, explain why and draft replies for me to review. Don’t send messages, change the repository or merge anything.",
      },
      {
        id: "paper",
        title: "US paper trading",
        text: "Trade US stocks only in Alpaca Paper Trading (https://paper-api.alpaca.markets) using IEX market data. Read the paper account’s actual starting equity before trading. Choose your strategy and aim to keep maximum drawdown at or below 10%. Build a dashboard showing cumulative returns versus SPY and drawdowns. Never trade live or write down API keys.",
      },
      {
        id: "x",
        title: "Grow my X account",
        text: "Grow my X (Twitter) account organically by sharing practical tips for AI developers. Each week, review post views, follower growth and questions in replies. Use those findings to propose a posting schedule and draft 3 original posts. Publish each post only after I approve it.",
      },
    ],
  },
  zh: {
    heading: "你的第一个正式目标",
    hint: "点选一个建议再修改，也可以自己写。",
    submit: "开始执行目标",
    placeholder: "你希望 Mimico 帮你实现什么？",
    ideas: [
      {
        id: "ads",
        title: "电商广告投放",
        text: "比较过去 14 天店铺各广告活动平均每笔订单的广告成本。在总预算不变的情况下，给出下周的预算分配方案和理由。不要修改投放设置或花钱。",
      },
      {
        id: "classifier",
        title: "机器学习模型优化",
        text: "在不增加推理延迟的前提下提高分类模型的 F1 分数。用同一验证集汇报优化前后的分数和延迟，说明还有哪些取舍，保留可供审核的模型，不要上线。",
      },
      {
        id: "industry",
        title: "行业情报监测",
        text: "每周一回顾过去 7 天 AI 行业的新品发布和价格变化，挑出最多 3 条重要动态。每条附上发布日期和原文链接，说明可能的影响，并建议如何应对。",
      },
      {
        id: "open-source",
        title: "开源项目运营",
        text: "梳理我的仓库过去 7 天新增的 Issue 和 PR，选出最需要优先处理的 3 项，说明理由并拟好回复供我审核。不要发送消息、修改仓库或合并代码。",
      },
      {
        id: "paper",
        title: "量化交易 · 美股模拟盘",
        text: "仅在 Alpaca Paper Trading（https://paper-api.alpaca.markets）做美股模拟交易，使用 IEX 行情。交易前从模拟账户读取实际起始净值。自主选择策略，力争把最大回撤控制在 10% 以内。搭建看板，对比组合与 SPY 的累计收益曲线，展示回撤变化。禁止实盘交易，不要写入密钥。",
      },
      {
        id: "x",
        title: "X 账号运营",
        text: "帮我运营 X（Twitter）账号，分享 AI 开发实战经验，吸引更多开发者主动关注。每周查看帖子浏览量、粉丝增长和评论里的问题，据此调整选题，拟定发布计划并起草 3 条原创帖子。每条都要经我确认后才能发布。",
      },
    ],
  },
  ja: {
    heading: "最初の目標を決める",
    hint: "候補を選んで編集するか、自分で目標を書いてください。",
    submit: "この目標で始める",
    placeholder: "Mimico に何を達成してほしいですか？",
    ideas: [
      {
        id: "ads",
        title: "EC 広告の予算配分",
        text: "過去 14 日間の注文 1 件あたりの広告費を、ショップのキャンペーン別に比較してください。総予算を変えずに来週の配分案を作り、理由を説明してください。配信設定の変更や支払いはしないでください。",
      },
      {
        id: "classifier",
        title: "機械学習モデルの改善",
        text: "推論の遅延を増やさずに分類モデルの F1 スコアを改善してください。同じ検証データで改善前後の F1 と遅延を報告し、残る課題を説明してください。本番には反映せず、レビュー用に保存してください。",
      },
      {
        id: "industry",
        title: "業界動向の調査",
        text: "毎週月曜日に、過去 7 日間の AI 業界の新製品発表と価格変更から、重要なものを最大 3 件選んでください。それぞれの発表日と一次情報へのリンク、予想される影響、対応案をまとめてください。",
      },
      {
        id: "open-source",
        title: "オープンソースの運営",
        text: "私のリポジトリで過去 7 日間に作成された Issue とプルリクエストから、優先すべき 3 件を選んでください。理由を添えて返信案を作り、私の確認を待ってください。メッセージの送信、リポジトリの変更、マージはしないでください。",
      },
      {
        id: "paper",
        title: "米国株の模擬取引",
        text: "Alpaca Paper Trading（https://paper-api.alpaca.markets）でのみ、IEX の相場データを使って米国株の模擬取引を行ってください。取引前に模擬口座から実際の純資産額を取得し、初期値としてください。戦略は自由に選び、最大ドローダウンを 10% 以内に抑えることを目指してください。累積リターンを SPY と比較し、ドローダウンの推移も示すダッシュボードを作ってください。実取引と API キーの記録は禁止です。",
      },
      {
        id: "x",
        title: "X アカウント運用",
        text: "AI 開発者向けに実践的なヒントを発信し、X（Twitter）で広告に頼らずフォロワーを増やしてください。毎週、表示回数、フォロワーの増減、返信に寄せられた質問をもとにテーマを見直し、投稿予定とオリジナルの投稿案を 3 件作成してください。投稿ごとに私の承認を得てから公開してください。",
      },
    ],
  },
  es: {
    heading: "Tu primer objetivo real",
    hint: "Elige una idea y edítala o escribe tu propio objetivo.",
    submit: "Empezar con este objetivo",
    placeholder: "¿Qué quieres que consiga Mimico?",
    ideas: [
      {
        id: "ads",
        title: "Anuncios para tu tienda",
        text: "Compara el coste por pedido de las campañas publicitarias de mi tienda durante los últimos 14 días. Propón cómo repartir el mismo presupuesto la próxima semana y explica por qué. No modifiques las campañas ni gastes dinero.",
      },
      {
        id: "classifier",
        title: "Mejorar un modelo de ML",
        text: "Mejora el F1 de mi clasificador sin aumentar la latencia. Informa del F1 y de la latencia antes y después con el mismo conjunto de validación. Explica las limitaciones y deja el modelo listo para revisar, sin desplegarlo.",
      },
      {
        id: "industry",
        title: "Seguir las novedades del sector",
        text: "Cada lunes, revisa los lanzamientos de productos y cambios de precios en el sector de la IA de los últimos 7 días. Elige hasta 3 novedades clave. Indica la fecha, el enlace a la fuente original, el posible impacto y una acción recomendada para cada una.",
      },
      {
        id: "open-source",
        title: "Proyecto de código abierto",
        text: "Revisa las incidencias y las pull requests abiertas en mi repositorio en los últimos 7 días. Elige las 3 más urgentes, explica por qué y redacta respuestas para que las revise. No envíes mensajes, modifiques el repositorio ni fusiones cambios.",
      },
      {
        id: "paper",
        title: "Simulación de bolsa en EE. UU.",
        text: "Simula la compraventa de acciones de EE. UU. solo en Alpaca Paper Trading (https://paper-api.alpaca.markets) con datos de IEX. Antes de operar, consulta el valor neto inicial de la cuenta simulada. Elige la estrategia e intenta limitar la caída máxima al 10 %. Crea un panel que compare la rentabilidad acumulada con la de SPY y muestre las caídas. No operes con dinero real ni registres claves de API.",
      },
      {
        id: "x",
        title: "Gestionar mi cuenta de X",
        text: "Atrae seguidores a mi cuenta de X (Twitter) sin pagar publicidad. Comparte consejos prácticos para desarrolladores de IA. Cada semana, revisa las visualizaciones, el crecimiento de seguidores y las preguntas en las respuestas. Usa esos datos para ajustar los temas, proponer un calendario y redactar 3 publicaciones originales. Publica cada una solo con mi aprobación previa.",
      },
    ],
  },
  fr: {
    heading: "Votre premier objectif concret",
    hint: "Choisissez une idée à modifier ou rédigez votre propre objectif.",
    submit: "Démarrer avec cet objectif",
    placeholder: "Que souhaitez-vous accomplir avec Mimico ?",
    ideas: [
      {
        id: "ads",
        title: "Publicité e-commerce",
        text: "Compare le coût par commande des campagnes publicitaires de ma boutique sur les 14 derniers jours. Propose une répartition du même budget pour la semaine prochaine et justifie tes choix. Ne modifie aucune campagne et n’engage aucune dépense.",
      },
      {
        id: "classifier",
        title: "Améliorer un modèle prédictif",
        text: "Améliore le score F1 de mon classifieur sans augmenter la latence. Mesure les deux avant et après sur le même jeu de validation. Précise les limites et conserve le modèle pour examen, sans le déployer.",
      },
      {
        id: "industry",
        title: "Veille sectorielle",
        text: "Chaque lundi, examine les lancements de produits et les changements de tarifs dans le secteur de l’IA sur les 7 derniers jours. Retiens jusqu’à 3 annonces majeures. Pour chacune, indique la date, le lien vers la source originale, les effets possibles et une action à envisager.",
      },
      {
        id: "open-source",
        title: "Gérer un projet open source",
        text: "Examine les issues et les pull requests ouvertes dans mon dépôt au cours des 7 derniers jours. Choisis les 3 plus urgentes, justifie ce choix et rédige des réponses pour que je les relise. N’envoie aucun message, ne modifie pas le dépôt et ne fusionne aucun changement.",
      },
      {
        id: "paper",
        title: "Simulation sur actions américaines",
        text: "Simule les transactions sur actions américaines uniquement dans Alpaca Paper Trading (https://paper-api.alpaca.markets) avec les données d’IEX. Avant tout ordre, relève la valeur nette initiale du compte simulé. Choisis ta stratégie et vise une baisse maximale de 10 % ou moins. Crée un tableau de bord qui compare le rendement cumulé à celui de SPY et montre les baisses depuis les sommets. N’envoie aucun ordre réel et ne consigne aucune clé API.",
      },
      {
        id: "x",
        title: "Animer mon compte X",
        text: "Développe mon audience sur X (Twitter) sans publicité payante avec des conseils pratiques pour les développeurs en IA. Chaque semaine, analyse les vues, l’évolution du nombre d’abonnés et les questions reçues. Adapte les sujets, propose un calendrier et rédige 3 posts originaux. Attends mon accord avant de publier chaque post.",
      },
    ],
  },
};

// Small sprites on a 16 × 16 grid. Each uses the card's accent for its main ink.
export const icons = {
  // Shop with a striped awning
  ads: `<path fill="#99507b" d="M2 6h12v9H2z"/>
   <path fill="#ffbe79" d="M2 8h12v6H2z"/>
   <path fill="#412443" d="M3 9h5v4H3zm6 0h4v5H9z"/>
   <path fill="#a4ecff" d="M4 9h4v3H4z"/>
   <path fill="#fff5db" d="M4 9h2v1H4zm6 2h1v1h-1z"/>
   <path fill="currentColor" d="M3 1h10v2h1v2h1v2h-1v1h-2V7h-1v1H9V7H7v1H5V7H4v1H2V7H1V5h1V3h1z"/>
   <path fill="#fff0cb" d="M5 2h2v3H6v2H4V5h1zm4 0h2v3h1v2h-2V5H9z"/>
   <path fill="#dd693d" d="M1 5h3v2H1zm5 0h4v2H6zm6 0h3v2h-3z"/>
   <path fill="#ffdf94" d="M1 14h14v1H1z"/>`,
  // Processor
  classifier: `<path fill="#7b65be" d="M4 1h2v14H4zm3 0h2v14H7zm3 0h2v14h-2zM1 4h14v2H1zm0 3h14v2H1zm0 3h14v2H1z"/>
   <path fill="currentColor" d="M3 3h10v10H3z"/>
   <path fill="#f1eaff" d="M3 3h9v1H4v6H3z"/>
   <path fill="#6442ac" d="M5 5h6v6H5z"/>
   <path fill="#eae2ff" d="M7 6h2v1h1v2H9v1H7V9H6V7h1z"/>
   <path fill="#ab83fe" d="M7 7h2v2H7z"/>`,
  // A telescope pointed at a star
  industry: `<path fill="#9381c4" d="M6 9h2v2h1v2h1v2H8v-2H6v2H4v-2h1v-2h1z"/>
   <path fill="#5671bd" d="M1 9h3V7h3V5h3V3h2v2h1v2h1v2h-3v1H8v1H4v1H2v-1H1z"/>
   <path fill="currentColor" d="M1 9h3V7h3V5h3V3h2v2h1v2h-3v1H7v1H4v1H1z"/>
   <path fill="#d9fcff" d="M9 3h2v2H9zM6 6h2v1H6zM3 8h1v1H3z"/>
   <path fill="#345298" d="M10 4h1v2h1v2h-1V7h-1zM5 7h1v2H5z"/>
   <path fill="#ffe794" d="M3 1h1v1h1v1H4v1H3V3H2V2h1zm10 10h1v1h-1z"/>`,
  // A source-control branch
  "open-source": `<path fill="#4ea278" d="M3 4h2v9H3zm1 5h5V8h2V6h2v3h-1v1h-2v1H4z"/>
   <path fill="currentColor" d="M3 4h1v8H3zm1 5h5V8h2V6h1v2h-1v1H9v1H4zM2 1h4v1h1v3H6v1H2V5H1V2h1zm0 10h4v1h1v2H6v1H2v-1H1v-2h1zM10 2h4v1h1v3h-1v1h-4V6H9V3h1z"/>
   <path fill="#284953" d="M3 3h2v2H3zm0 9h2v2H3zm8-8h2v2h-2z"/>
   <path fill="#e6ffca" d="M2 1h3v1H2zm8 1h3v1h-3zM2 11h3v1H2z"/>`,
  // Candlesticks
  paper: `<path fill="#846aa8" d="M1 14h14v1H1zM1 3h1v1H1zm4 0h1v1H5zm5 8h1v1h-1z"/>
   <path fill="#65efce" d="M3 6h1v7H3zM2 8h3v4H2zM13 1h1v8h-1zM12 3h3v4h-3z"/>
   <path fill="#b3ffef" d="M2 8h3v1H2zM12 3h3v1h-3z"/>
   <path fill="currentColor" d="M8 2h1v10H8zM7 4h3v6H7z"/>
   <path fill="#ffdae9" d="M7 4h3v1H7z"/>
   <path fill="#d65a8a" d="M7 9h3v1H7z"/>`,
  // A speech bubble with a pixel X
  x: `<path fill="#427e9b" d="M3 2h10v1h1v1h1v7h-1v1h-1v1H8v1H7v1H5v-2H3v-1H2v-1H1V4h1V3h1z"/>
   <path fill="currentColor" d="M3 1h10v1h1v1h1v7h-1v1h-1v1H8v1H7v1H5v-2H3v-1H2v-1H1V3h1V2h1z"/>
   <path fill="#d7fff7" d="M3 1h9v1H3zM2 2h1v1H2zM1 3h1v5H1z"/>
   <path fill="#1e2750" d="M4 3h2v1h1v1h2V4h1V3h2v1h-1v1h-1v1H9v1h1v1h1v1h1v1h-2V9H9V8H7v1H6v1H4V9h1V8h1V7h1V6H6V5H5V4H4z"/>`,
};

export function suggestions(language) {
  return goalIdeas[language]?.ideas ?? goalIdeas.en.ideas;
}

export function goalForHash(language, hash) {
  return (
    suggestions(language).find(({ id }) => id && hash === "#" + id)?.text ?? ""
  );
}

// Keep the original example helper available to existing imports.
export function paperGoal(language) {
  return goalForHash(language, "#paper");
}
