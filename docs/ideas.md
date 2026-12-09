
preserve divs:
    - with contenteditable attributes  [DONE]
    - containing `lang` attribute,  `lang="en"`
    - replace </div> by `\n`

find: 
```html
<!-- Suggest the RSS-->
<link href="..." type="application/rss+xml" title="..." rel="alternate" name="rss">

<!-- Title  & description -->
<title>Все статьи подряд &#x2F; Хабр</title>
<link rel="image_src" href="/process.php?d=NmTztf%2Fyqel9jArBmeBYsQ4eg69xHvonM2yN1w%3D%3D&amp;b=1" data-hid="2a79c45">
<meta name="description" content="Все статьи в порядке публикации на Хабре">
<meta property="og:description" content="Все статьи в порядке публикации на Хабре">
<meta property="og:title" content="Все статьи подряд / Хабр">

<!-- the imnage preview -->
<meta itemprop="image" content="/img/habr_ru.png">
<meta property="og:image" content="/img/habr_ru.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="aiturec:image" content="/img/habr_ru.png">
<meta name="twitter:image" content="/img/habr_ru.png">
<meta property="vk:image" content="/img/habr_ru.png?format=vk">

<!-- Detect language -->
<meta property="og:locale" content="ru_RU">
<meta property="og:type" content="website">
<html lang="ru">
<html itemscope="" itemtype="http://schema.org/WebPage" lang="en-FR">

<!-- Detect charset-->
<meta charset="UTF-8">
<link rel="sitemap" type="application/xml" href="/sitemap.xml"/>
```

## Proxy server

Implement a proxy server, convert:
- <a hrer="">
- <form action="/search">

## Syntax higligter

for `<code data-lang="rust`

## processing <Link> tags

preserve:  `<link rel="icon" href="y18.svg">`
disable: `<link rel="stylesheet" type="text/css" href="news.css?nWNYcQ7X3845HJabfmRR">`
preserve: `<link rel="alternate" type="application/rss+xml" title="RSS" href="rss">`