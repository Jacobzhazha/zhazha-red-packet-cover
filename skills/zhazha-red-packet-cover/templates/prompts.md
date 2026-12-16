# 微信红包封面设计提示词

## 多张静态图组成一个动作

先画一张定稿，后续每次附上同一张参考图和一个动作状态。把下面的括号替换成具体内容，每次只出一张独立的画面。

> 以参考图为基准，保持 3:4 竖构图、镜头位置、角色比例、色彩、光线和背景不变。这次只改【动作部位】，状态为【当前动作】。画面上方留给祝福语，底部留给按钮。不要文字、水印、分格、边框或聊天界面。

| 主题 | 各张图依次画什么 | 播放方式 |
| --- | --- | --- |
| 红灯笼 | 绳子向左偏 8°、7°、4°、垂直、向右偏 4°、7°、8°，悬挂点不变，流苏略滞后 | 往返 |
| 小猫眨眼 | 睁眼、眼皮略低、半闭、只留细缝、闭眼 | 往返 |
| 朱门启春 | 门紧闭、透出一线光、打开四分之一、半开露出羊角、露出小羊、前蹄跨过门槛、站定 | 顺序 |
| 鎏金造物 | 金箔分散、聚拢、折出身体、长出四肢、折出羊角、丝带环绕、金光掠过 | 顺序 |

用下方的结束帧确定形象，再按表中动作逐张绘制。只有用户明确要求生成视频时，才使用视频提示词。

### 朱门启春 · 推门见羊

**1. 结束帧（3:4）**
```text
3:4 vertical luxury 3D editorial illustration for a WeChat red packet cover. Imperial palace lacquer vermilion wall with carved crimson-and-gold double doors swung wide open inward, revealing a radiant golden winter morning courtyard with soft drifting snow and floating gold plum blossom petals. Stepping confidently over the wooden threshold at center frame (38% to 75% vertical zone) is an adorable carved white-jade baby lamb wearing a delicate crimson silk neck cord with a matte-gold cloud-lock charm and an embroidered champagne-gold saddle. Top 30% clean dark vermilion wall and warm golden doorway top for text readability, bottom 22% dark crimson palace steps leaving clean room for a bottom round button. Tactile matte lacquer, warm porcelain jade sheen, Museum-grade lighting, zero text, zero watermark.
```

**2. 起始帧（以结束帧为参考）**
```text
Edit the reference image with 100% locked identical camera, wall, plum branches, and steps: completely remove the white lamb and close both carved vermilion-and-gold palace double doors flush shut with brass ring knockers centered side by side. Add a dramatic vertical beam of warm golden dawn sunlight glowing softly through the narrow center seam between the closed doors and casting warm light onto the crimson steps. Zero text, zero watermark.
```

**3. 仅限指定视频时使用的动作提示词**
```text
Locked-off symmetrical camera, luxury cinematic product reveal. Starting with the carved vermilion-and-gold palace double doors closed flush with warm golden dawn light glowing through the center seam, both doors swing inward smoothly and grandly in unison, unleashing radiant warm winter morning sunlight, drifting golden snowflakes, and fluttering gold plum petals outward. Emerging gracefully from the sunlit snow courtyard, the carved white-jade baby lamb trots briskly forward to the threshold, stepping its front hoof confidently over the step and looking straight into camera with a gentle blink. Smooth luxury commercial motion, zero camera shake, zero text.
```

**4. 配套破框挂件元素生图提示词（4:3，纯白底 `#FFFFFF`）**
```text
Studio-isolated 3D sculptural white-jade baby lamb head and tiny folded front hooves peeking playfully over a clean straight horizontal edge, wearing a crimson silk cord and matte-gold cloud-lock charm, flanked symmetrically by two slender champagne-gold plum blossom twigs with tiny red enamel blossoms. Placed on a pure flat solid #FFFFFF white background, zero cast shadow, generous white margins around all sides, zero text.
```

---

### 鎏金造物 · 丝带折纸成羊

**1. 结束帧（3:4）**
```text
3:4 vertical haute-couture luxury jewelry campaign artwork on a deep matte velvet burgundy lacquer backdrop (#360B11). Centered cleanly in the middle safe zone (38% to 76% height) is a sculptural brushed champagne-gold faceted origami baby lamb captured mid-leap, gracefully encircled by a flowing double-sided matte-crimson silk and brushed champagne-gold foil spiral ribbon and a delicate orbiting ring of golden stardust. Top 32% pure clean deep burgundy velvet space for text readability, bottom 22% dark velvet negative space cleanly above a bottom round button. Crisp metallic facet highlights, fine jewelry holiday campaign lighting, zero text, zero watermark.
```

**2. 起始帧（以结束帧为参考）**
```text
Edit the reference image with 100% locked camera and identical deep velvet burgundy backdrop: completely remove the golden origami lamb, keeping the exact crimson-and-gold S-spiral silk ribbon and golden stardust orbit, and fill the empty central space with dozens of floating triangular brushed champagne-gold origami foil shards swirling inward as if about to assemble mid-air. Zero text, zero watermark.
```

**3. 仅限指定视频时使用的动作提示词**
```text
Locked-off studio camera, haute-couture luxury jewelry commercial animation on a deep matte velvet burgundy backdrop. The double-sided matte-crimson silk and brushed champagne-gold ribbon whips and spirals dynamically upward in smooth billowing silk physics while floating faceted champagne-gold triangular origami foil shards accelerate into a shimmering golden vortex at center frame, magnetically snapping, folding, and locking together mid-air to sculpt the gleaming 3D champagne-gold origami baby lamb in mid-leap. A luminous specular light ripples across its metallic facets and champagne stardust orbits gracefully. Zero camera shake, zero text, zero watermark.
```

**4. 配套破框挂件元素生图提示词（4:3，纯白底 `#FFFFFF`）**
```text
Studio-isolated haute-couture asymmetrical luxury bow crafted from matte-crimson silk and brushed champagne-gold double-sided ribbon with graceful curling tails, accompanied by three small floating faceted champagne-gold origami diamond stars above the bow. Pure flat solid #FFFFFF white background, zero cast shadow, generous white margin on all sides, zero text.
```

---

## 静态封面

### 极光与晚霞
```text
3:4竖版治愈系商业插画，微信红包封面安全区构图：顶部32%为深靛蓝渐变为暮紫的干净夜空留白，底部24%为柔和暗蓝紫柔焦云雾过渡，主体稳居中段36%–76%。主体是一朵层次蓬松、内部透出温暖蜜桃粉、珊瑚橙与柔金极光的发光云团，边缘点缀细碎流光星尘，细腻水粉与棉质纸张肌理，克制通透、浪漫静谧，无人物、无文字、无水印。
```

### 冬夜雪屋
```text
3:4竖版微缩电影感插画，微信红包封面安全区构图：顶部32%为静谧午夜松绿蓝夜空留白飘落细雪，底部24%为干净深蓝雪地阴影，主体居中段36%–76%。中央是一座精致的微缩玻璃球质感北欧木屋，屋顶覆雪、窗透暖琥珀灯光，两旁点缀挂着微弱暖黄星灯的墨绿冷杉，拒绝俗气红配绿，哑光电影柔光与微缩景深，无文字、无水印。
```

### 陶瓷萌宠
```text
3:4竖版高端潮玩静物摄影，微信红包封面安全区构图：顶部32%为低饱和暖杏灰纯色柔雾留白，底部24%为柔和前景阴影，主体稳居中段36%–76%。主体是一只圆润可爱的【橘白短毛猫】造型哑光白瓷暖釉手作摆件，颈系克制的暗红丝绒小领结配微型哑金铜铃，抱着一颗温润小金柿。柔光箱棚拍，釉面温润细腻，无塑料反光、无文字、无水印。
```

### 双鲤跃光
```text
3:4竖版当代东方琉璃艺术摄影，微信红包封面安全区构图：顶部32%为深墨靛蓝静谧水面留白，底部24%为柔和暗蓝水影，主体居中段36%–76%。两条半透明琉璃与白瓷质感锦鲤（暖朱砂金红配珍珠香槟白）呈优雅对称游姿，薄纱透光鱼鳍轻舒，水面泛起克制暖金波光与微细浮金箔。博物馆典藏级棚拍布光，无文字、无水印。
```
