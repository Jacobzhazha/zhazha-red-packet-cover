# 高审美微信动态红包封面提示词库（v3.0 · 关键帧与素材设计）

> 适用模型：宿主当前可用且已获授权的图像或视频工具。羊年仅作示例，主体跟随用户要求。
> 构图参考：**生图固定 `3:4` 竖版、画面零文字零水印、主体稳居画面中段 `40%–80%`**；需要把 3:4 无损主体放入只收 9:16 的视频模型时，先运行 `pack_cover.py extend9x16` 上下无缝延展防裁边。

---

## 一、大牌级 3 秒动态揭晓模板（首尾帧联动）

### 模板 L1｜故宫漆金 · 推门见瑞兽（2027 羊年/国风高定标杆）

**1. 高潮结束帧生图提示词（3:4）**
```text
3:4 vertical luxury 3D editorial illustration for a WeChat red packet cover. Imperial palace lacquer vermilion wall with carved crimson-and-gold double doors swung wide open inward, revealing a radiant golden winter morning courtyard with soft drifting snow and floating gold plum blossom petals. Stepping confidently over the wooden threshold at center frame (38% to 75% vertical zone) is an adorable carved white-jade baby lamb wearing a delicate crimson silk neck cord with a matte-gold cloud-lock charm and an embroidered champagne-gold saddle. Top 38% clean dark vermilion wall and warm golden doorway top for text readability, bottom 22% dark crimson palace steps leaving clean room for a bottom round button. Tactile matte lacquer, warm porcelain jade sheen, Museum-grade lighting, zero text, zero watermark.
```

**2. 起始帧改图提示词（基于高潮帧锁定机位）**
```text
Edit the reference image with 100% locked identical camera, wall, plum branches, and steps: completely remove the white lamb and close both carved vermilion-and-gold palace double doors flush shut with brass ring knockers centered side by side. Add a dramatic vertical beam of warm golden dawn sunlight glowing softly through the narrow center seam between the closed doors and casting warm light onto the crimson steps. Zero text, zero watermark.
```

**3. 3 秒首尾帧动态视频提示词（起始帧 → 结束帧）**
```text
Locked-off symmetrical camera, luxury cinematic product reveal. Starting with the carved vermilion-and-gold palace double doors closed flush with warm golden dawn light glowing through the center seam, both doors swing inward smoothly and grandly in unison, unleashing radiant warm winter morning sunlight, drifting golden snowflakes, and fluttering gold plum petals outward. Emerging gracefully from the sunlit snow courtyard, the carved white-jade baby lamb trots briskly forward to the threshold, stepping its front hoof confidently over the step and looking straight into camera with a gentle blink. Smooth luxury commercial motion, zero camera shake, zero text.
```

**4. 配套破框挂件元素生图提示词（4:3，纯白底 `#FFFFFF`）**
```text
Studio-isolated 3D sculptural white-jade baby lamb head and tiny folded front hooves peeking playfully over a clean straight horizontal edge, wearing a crimson silk cord and matte-gold cloud-lock charm, flanked symmetrically by two slender champagne-gold plum blossom twigs with tiny red enamel blossoms. Placed on a pure flat solid #FFFFFF white background, zero cast shadow, generous white margins around all sides, zero text.
```

---

### 模板 L3｜鎏金造物 · 丝带折纸成兽（高奢珠宝大片标杆）

**1. 高潮结束帧生图提示词（3:4）**
```text
3:4 vertical haute-couture luxury jewelry campaign artwork on a deep matte velvet burgundy lacquer backdrop (#360B11). Centered cleanly in the middle safe zone (38% to 76% height) is a sculptural brushed champagne-gold faceted origami baby lamb captured mid-leap, gracefully encircled by a flowing double-sided matte-crimson silk and brushed champagne-gold foil spiral ribbon and a delicate orbiting ring of golden stardust. Top 38% pure clean deep burgundy velvet space for text readability, bottom 22% dark velvet negative space cleanly above a bottom round button. Crisp metallic facet highlights, original holiday jewelry aesthetic, zero text, zero watermark.
```

**2. 起始帧改图提示词（基于高潮帧锁定机位）**
```text
Edit the reference image with 100% locked camera and identical deep velvet burgundy backdrop: completely remove the golden origami lamb, keeping the exact crimson-and-gold S-spiral silk ribbon and golden stardust orbit, and fill the empty central space with dozens of floating triangular brushed champagne-gold origami foil shards swirling inward as if about to assemble mid-air. Zero text, zero watermark.
```

**3. 3 秒首尾帧动态视频提示词（起始帧 → 结束帧）**
```text
Locked-off studio camera, haute-couture luxury jewelry commercial animation on a deep matte velvet burgundy backdrop. The double-sided matte-crimson silk and brushed champagne-gold ribbon whips and spirals dynamically upward in smooth billowing silk physics while floating faceted champagne-gold triangular origami foil shards accelerate into a shimmering golden vortex at center frame, magnetically snapping, folding, and locking together mid-air to sculpt the gleaming 3D champagne-gold origami baby lamb in mid-leap. A luminous specular light ripples across its metallic facets and champagne stardust orbits gracefully. Zero camera shake, zero text, zero watermark.
```

**4. 配套破框挂件元素生图提示词（4:3，纯白底 `#FFFFFF`）**
```text
Studio-isolated haute-couture asymmetrical luxury bow crafted from matte-crimson silk and brushed champagne-gold double-sided ribbon with graceful curling tails, accompanied by three small floating faceted champagne-gold origami diamond stars above the bow. Pure flat solid #FFFFFF white background, zero cast shadow, generous white margin on all sides, zero text.
```

---

## 二、4 套全年通用高颜值静态/轻动态模板（3:4）

### 模板 S1｜治愈极光晚霞云朵（全年通用）
```text
3:4竖版治愈系商业插画，微信红包封面安全区构图：顶部38%为深靛蓝渐变为暮紫的干净夜空留白，底部24%为柔和暗蓝紫柔焦云雾过渡，主体稳居中段40%–76%。主体是一朵层次蓬松、内部透出温暖蜜桃粉、珊瑚橙与柔金极光的发光云团，边缘点缀细碎流光星尘，细腻水粉与棉质纸张肌理，克制通透、浪漫静谧，无人物、无文字、无水印。
```

### 模板 S2｜静谧北欧冬夜雪屋（圣诞/跨年质感款）
```text
3:4竖版微缩电影感插画，微信红包封面安全区构图：顶部38%为静谧午夜松绿蓝夜空留白飘落细雪，底部24%为干净深蓝雪地阴影，主体居中段40%–76%。中央是一座精致的微缩玻璃球质感北欧木屋，屋顶覆雪、窗透暖琥珀灯光，两旁点缀挂着微弱暖黄星灯的墨绿冷杉，拒绝俗气红配绿，哑光电影柔光与微缩景深，无文字、无水印。
```

### 模板 S3｜温润哑光陶瓷萌宠（替换括号即可定制自家宠物）
```text
3:4竖版高端潮玩静物摄影，微信红包封面安全区构图：顶部38%为低饱和暖杏灰纯色柔雾留白，底部24%为柔和前景阴影，主体稳居中段40%–76%。主体是一只圆润可爱的【橘白短毛猫】造型哑光白瓷暖釉手作摆件，颈系克制的暗红丝绒小领结配微型哑金铜铃，抱着一颗温润小金柿。柔光箱棚拍，釉面温润细腻，无塑料反光、无文字、无水印。
```

### 模板 S4｜暗金琉璃 · 双鲤跃光（适用于主图或 A 模式）
```text
3:4竖版当代东方琉璃艺术摄影，微信红包封面安全区构图：顶部38%为深墨靛蓝静谧水面留白，底部24%为柔和暗蓝水影，主体居中段40%–76%。两条半透明琉璃与白瓷质感锦鲤（暖朱砂金红配珍珠香槟白）呈优雅对称游姿，薄纱透光鱼鳍轻舒，水面泛起克制暖金波光与微细浮金箔。博物馆典藏级棚拍布光，无文字、无水印。
```
