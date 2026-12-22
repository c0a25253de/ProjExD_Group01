import math
import os
import random
import sys
import time
import pygame as pg


WIDTH = 1100  # ゲームウィンドウの幅
HEIGHT = 650  # ゲームウィンドウの高さ
JP_FONT = "msgothic,meiryo,yugothic,hgp創英角ﾎﾟｯﾌﾟ体"  # 日本語表示に使うフォント（先頭から順に探す）
CROWD_NUM = 8  # 敵機がこの数以上集まると，こうかとんを円状に囲む
RING_RADIUS = 250  # 円状に囲むときの半径
os.chdir(os.path.dirname(os.path.abspath(__file__)))


def check_bound(obj_rct: pg.Rect) -> tuple[bool, bool]:
    """
    オブジェクトが画面内or画面外を判定し，真理値タプルを返す関数
    引数：こうかとんや爆弾，ビームなどのRect
    戻り値：横方向，縦方向のはみ出し判定結果（画面内：True／画面外：False）
    """
    yoko, tate = True, True
    if obj_rct.left < 0 or WIDTH < obj_rct.right:
        yoko = False
    if obj_rct.top < 0 or HEIGHT < obj_rct.bottom:
        tate = False
    return yoko, tate


def calc_orientation(org: pg.Rect, dst: pg.Rect) -> tuple[float, float]:
    """
    orgから見て，dstがどこにあるかを計算し，方向ベクトルをタプルで返す
    引数1 org：爆弾SurfaceのRect
    引数2 dst：こうかとんSurfaceのRect
    戻り値：orgから見たdstの方向ベクトルを表すタプル
    """
    x_diff, y_diff = dst.centerx-org.centerx, dst.centery-org.centery
    norm = math.sqrt(x_diff**2+y_diff**2)
    if norm == 0:  # 同じ位置にいる場合は0除算を避ける
        return 0.0, 0.0
    return x_diff/norm, y_diff/norm


def calc_spawn_setting(score: int) -> tuple[int, int]:
    """
    スコアに応じて，敵機の出現間隔と一度に出現する数を計算する
    スコアが上がるほど，敵機が短い間隔でたくさん出現する
    引数 score：現在のスコア
    戻り値：（出現間隔[フレーム]，一度に出現する数）のタプル
    """
    interval = max(40, 200 - (score // 20) * 10)  # 20点ごとに10フレーム短くなる（最短40フレーム）
    num = 1 + score // 100  # 100点ごとに1体ずつ増える
    return interval, num


def set_enemy_targets(emys: pg.sprite.Group, bird: "Bird"):
    """
    各敵機の目標位置（停止位置）を決める
    ・敵機が少ないとき：こうかとんから各敵機の間合い（keep_dist）だけ離れた位置
    ・敵機がCROWD_NUM体以上のとき：こうかとんを中心とする半径RING_RADIUSの円周上に等間隔
    引数1 emys：敵機のGroup
    引数2 bird：こうかとん
    """
    bx, by = bird.rect.center
    emy_lst = emys.sprites()
    n = len(emy_lst)
    if n >= CROWD_NUM:
        # こうかとんから見た角度の順に並べ，その順番で円周上の位置を割り当てる（交差を防ぐ）
        emy_lst.sort(key=lambda e: math.atan2(e.rect.centery-by, e.rect.centerx-bx))
        base = math.atan2(emy_lst[0].rect.centery-by, emy_lst[0].rect.centerx-bx)
        for i, emy in enumerate(emy_lst):
            theta = base + 2*math.pi*i/n
            emy.set_target(bx+RING_RADIUS*math.cos(theta), by+RING_RADIUS*math.sin(theta))
    else:
        for emy in emy_lst:
            # こうかとんから敵機に向かう方向に，間合いの分だけ離れた位置
            vx, vy = calc_orientation(bird.rect, emy.rect)
            emy.set_target(bx+emy.keep_dist*vx, by+emy.keep_dist*vy)


class Bird(pg.sprite.Sprite):
    """
    ゲームキャラクター（こうかとん）に関するクラス
    """
    delta = {  # 押下キーと移動量の辞書
        pg.K_UP: (0, -1),
        pg.K_DOWN: (0, +1),
        pg.K_LEFT: (-1, 0),
        pg.K_RIGHT: (+1, 0),
    }
    scale = 0.5  # こうかとん画像の拡大率（小さめ）

    def __init__(self, num: int, xy: tuple[int, int]):
        """
        こうかとん画像Surfaceを生成する
        引数1 num：こうかとん画像ファイル名の番号
        引数2 xy：こうかとん画像の位置座標タプル
        """
        super().__init__()
        img0 = pg.transform.rotozoom(pg.image.load(f"fig/{num}.png"), 0, __class__.scale)
        img = pg.transform.flip(img0, True, False)  # デフォルトのこうかとん
        self.imgs = {
            (+1, 0): img,  # 右
            (+1, -1): pg.transform.rotozoom(img, 45, 1.0),  # 右上
            (0, -1): pg.transform.rotozoom(img, 90, 1.0),  # 上
            (-1, -1): pg.transform.rotozoom(img0, -45, 1.0),  # 左上
            (-1, 0): img0,  # 左
            (-1, +1): pg.transform.rotozoom(img0, 45, 1.0),  # 左下
            (0, +1): pg.transform.rotozoom(img, -90, 1.0),  # 下
            (+1, +1): pg.transform.rotozoom(img, -45, 1.0),  # 右下
        }
        self.dire = (+1, 0)
        self.image = self.imgs[self.dire]
        self.rect = self.image.get_rect()
        self.rect.center = xy
        self.speed = 6

    def change_img(self, num: int, screen: pg.Surface):
        """
        こうかとん画像を切り替え，画面に転送する
        引数1 num：こうかとん画像ファイル名の番号
        引数2 screen：画面Surface
        """
        self.image = pg.transform.rotozoom(pg.image.load(f"fig/{num}.png"), 0, __class__.scale)
        screen.blit(self.image, self.rect)

    def update(self, key_lst: list[bool], screen: pg.Surface):
        """
        押下キーに応じてこうかとんを移動させる
        引数1 key_lst：押下キーの真理値リスト
        引数2 screen：画面Surface
        """
        sum_mv = [0, 0]
        for k, mv in __class__.delta.items():
            if key_lst[k]:
                sum_mv[0] += mv[0]
                sum_mv[1] += mv[1]
        self.rect.move_ip(self.speed*sum_mv[0], self.speed*sum_mv[1])
        if check_bound(self.rect) != (True, True):
            self.rect.move_ip(-self.speed*sum_mv[0], -self.speed*sum_mv[1])
        if not (sum_mv[0] == 0 and sum_mv[1] == 0):
            self.dire = tuple(sum_mv)
            self.image = self.imgs[self.dire]
        screen.blit(self.image, self.rect)


class Bomb(pg.sprite.Sprite):
    """
    爆弾に関するクラス
    """
    colors = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255)]

    def __init__(self, emy: "Enemy", bird: Bird, angle0: float = 0):
        """
        爆弾円Surfaceを生成する
        引数1 emy：爆弾を投下する敵機
        引数2 bird：攻撃対象のこうかとん
        引数3 angle0：こうかとんへの方向からずらす角度[度]（弾幕用，デフォルト0）
        """
        super().__init__()
        rad = random.randint(5, 20)  # 爆弾円の半径：5以上20以下の乱数（小さめ）
        self.image = pg.Surface((2*rad, 2*rad))
        color = random.choice(__class__.colors)  # 爆弾円の色：クラス変数からランダム選択
        pg.draw.circle(self.image, color, (rad, rad), rad)
        self.image.set_colorkey((0, 0, 0))
        self.rect = self.image.get_rect()
        # 爆弾を投下するemyから見た攻撃対象のbirdの方向を計算
        vx, vy = calc_orientation(emy.rect, bird.rect)
        rad0 = math.radians(angle0)  # 方向ベクトルをangle0だけ回転させる
        self.vx = vx*math.cos(rad0) - vy*math.sin(rad0)
        self.vy = vx*math.sin(rad0) + vy*math.cos(rad0)
        self.rect.center = emy.rect.center
        self.speed = 6

    def update(self):
        """
        爆弾を速度ベクトルself.vx, self.vyに基づき移動させる
        """
        self.rect.move_ip(self.speed*self.vx, self.speed*self.vy)
        if check_bound(self.rect) != (True, True):
            self.kill()


class Beam(pg.sprite.Sprite):
    """
    ビームに関するクラス
    """
    spread_step = 10  # 拡散ビームの隣り合うビーム同士の角度[度]

    def __init__(self, bird: Bird, angle0: float = 0):
        """
        ビーム画像Surfaceを生成する
        引数1 bird：ビームを放つこうかとん
        引数2 angle0：こうかとんの向きからずらす角度[度]（拡散用，デフォルト0）
        """
        super().__init__()
        self.vx, self.vy = bird.dire
        angle = math.degrees(math.atan2(-self.vy, self.vx)) + angle0
        self.image = pg.transform.rotozoom(pg.image.load("fig/beam.png"), angle, 0.5)
        self.vx = math.cos(math.radians(angle))
        self.vy = -math.sin(math.radians(angle))
        self.rect = self.image.get_rect()
        self.rect.centery = bird.rect.centery+bird.rect.height*self.vy
        self.rect.centerx = bird.rect.centerx+bird.rect.width*self.vx
        self.x, self.y = float(self.rect.centerx), float(self.rect.centery)  # 小数の移動量を蓄積するための正確な座標
        self.speed = 10

    @classmethod
    def gen_spread(cls, bird: Bird, level: int) -> list["Beam"]:
        """
        こうかとんの向きを中心に，扇状に拡散するビームを生成する
        強化段階が1上がるごとに左右に1本ずつ増える（0：1本，1：3本，…，5：11本）
        引数1 bird：ビームを放つこうかとん
        引数2 level：ビーム追加（multi）の強化段階
        戻り値：Beamインスタンスのリスト
        """
        return [cls(bird, cls.spread_step*i) for i in range(-level, level+1)]

    def update(self):
        """
        ビームを速度ベクトルself.vx, self.vyに基づき移動させる
        """
        # Rectは整数しか扱えず拡散の角度がずれるため，小数の座標で移動させる
        self.x += self.speed*self.vx
        self.y += self.speed*self.vy
        self.rect.center = round(self.x), round(self.y)
        if check_bound(self.rect) != (True, True):
            self.kill()


class BoundBall(pg.sprite.Sprite):
    """
    画面内を跳ね回りながら敵機や爆弾を攻撃する玉のクラス
    レベルが上がるごとにサイズが大きくなる
    """
    def __init__(self, bird: Bird, level: int):
        """
        跳ね返り玉Surfaceを生成し，ランダムな方向に打ち出す
        引数1 bird：玉を打ち出すこうかとん（玉の初期位置になる）
        引数2 level：跳ね返り玉の強化段階
        """
        super().__init__()
        self.level = level
        self.image = None
        self.rect = None
        # 初期位置はこうかとんの座標
        self.x, self.y = float(bird.rect.centerx), float(bird.rect.centery)
        # ランダムな方向（斜め）に打ち出す
        angle = random.uniform(0, 2 * math.pi)
        self.speed = 7
        self.vx = math.cos(angle) * self.speed
        self.vy = math.sin(angle) * self.speed
        self._make_image(level)

    def _make_image(self, level: int):
        """
        レベルに応じたサイズの玉の画像を生成する
        引数 level：跳ね返り玉の強化段階
        """
        self.level = level
        rad = 10 + level * 8  # Lv.1で半径18, Lv.5で半径50
        self.image = pg.Surface((2 * rad, 2 * rad))
        pg.draw.circle(self.image, (255, 165, 0), (rad, rad), rad)  # オレンジ色
        pg.draw.circle(self.image, (255, 255, 200), (rad, rad), rad // 2)  # 芯を明るくする
        self.image.set_colorkey((0, 0, 0))
        self.rect = self.image.get_rect(center=(round(self.x), round(self.y)))

    def update(self, level: int):
        """
        玉を移動させ，画面端で跳ね返らせる。レベルが上がっていたらサイズ更新
        引数 level：跳ね返り玉の強化段階
        """
        if level != self.level:
            self._make_image(level)

        self.x += self.vx
        self.y += self.vy
        self.rect.center = (round(self.x), round(self.y))

        # 画面端での反射判定
        if self.rect.left < 0:
            self.rect.left = 0
            self.x = float(self.rect.centerx)
            self.vx = abs(self.vx)
        elif self.rect.right > WIDTH:
            self.rect.right = WIDTH
            self.x = float(self.rect.centerx)
            self.vx = -abs(self.vx)

        if self.rect.top < 0:
            self.rect.top = 0
            self.y = float(self.rect.centery)
            self.vy = abs(self.vy)
        elif self.rect.bottom > HEIGHT:
            self.rect.bottom = HEIGHT
            self.y = float(self.rect.centery)
            self.vy = -abs(self.vy)


class FunnelBeam(pg.sprite.Sprite):
    """
    ファンネルが発射する自動追尾・誘導ビームに関するクラス
    既存のbeamsグループに追加できるようSpriteとして定義
    """
    def __init__(self, start_pos: tuple[int, int], target_rect: pg.Rect):
        """
        ファンネルのビームを生成する
        引数1 start_pos：発射位置（ファンネルの中心座標）
        引数2 target_rect：狙う対象（敵機または爆弾）のRect
        """
        super().__init__()
        dummy_rect = pg.Rect(0, 0, 1, 1)
        dummy_rect.center = start_pos
        self.vx, self.vy = calc_orientation(dummy_rect, target_rect)
        angle = math.degrees(math.atan2(-self.vy, self.vx))
        self.image = pg.transform.rotozoom(pg.image.load("fig/beam.png"), angle, 0.35)
        self.rect = self.image.get_rect(center=start_pos)
        self.speed = 12

    def update(self):
        """
        ビームを速度ベクトルself.vx, self.vyに基づき移動させる
        """
        self.rect.move_ip(self.speed * self.vx, self.speed * self.vy)
        if check_bound(self.rect) != (True, True):
            self.kill()


class Funnel(pg.sprite.Sprite):
    """
    こうかとんの周りを回転し，自動で近くの敵機や爆弾を攻撃するファンネルクラス
    """
    radius = 70  # こうかとんからの距離（回転半径）
    angular_speed = 0.05  # 回転速度[ラジアン/フレーム]

    def __init__(self, index: int):
        """
        ファンネルSurfaceを生成する
        引数 index：ファンネルの通し番号（等間隔に配置するために使用）
        """
        super().__init__()
        self.index = index
        self.image = pg.Surface((24, 24), pg.SRCALPHA)
        # ファンネルの描画（青い外枠と水色のコア）
        pg.draw.circle(self.image, (0, 200, 255), (12, 12), 10)
        pg.draw.circle(self.image, (255, 255, 255), (12, 12), 5)
        pg.draw.circle(self.image, (0, 100, 255), (12, 12), 11, 2)
        self.rect = self.image.get_rect()
        self.fire_timer = 0  # 発射間隔計測用タイマー

    def update(
        self,
        bird: Bird,
        total: int,
        tmr: int,
        level: int,
        emys: pg.sprite.Group,
        bombs: pg.sprite.Group,
        beams: pg.sprite.Group,
    ):
        """
        こうかとんの周囲を回転させ，一定間隔で一番近い敵機（または爆弾）へビームを発射する
        引数1 bird：追従対象のこうかとん
        引数2 total：現在のファンネルの総数
        引数3 tmr：経過フレーム数
        引数4 level：ファンネル強化レベル（1〜5）
        引数5 emys：敵機のGroup
        引数6 bombs：爆弾のGroup
        引数7 beams：ビームのGroup（当たり判定を既存処理と共有するためここに追加）
        """
        # 1. こうかとんの周囲を等間隔で回転する
        base_angle = tmr * __class__.angular_speed
        angle = base_angle + (2 * math.pi * self.index / max(1, total))
        cx = bird.rect.centerx + __class__.radius * math.cos(angle)
        cy = bird.rect.centery + __class__.radius * math.sin(angle)
        self.rect.center = (round(cx), round(cy))

        # 2. レベルに応じた発射間隔で攻撃（Lv1: 90フレーム 〜 Lv5: 40フレーム）
        interval = max(40, 100 - level * 12)
        self.fire_timer += 1
        if self.fire_timer >= interval:
            target = self.find_nearest_target(emys, bombs)
            if target is not None:
                self.fire_timer = 0
                beams.add(FunnelBeam(self.rect.center, target.rect))

    def find_nearest_target(
        self,
        emys: pg.sprite.Group,
        bombs: pg.sprite.Group,
    ) -> pg.sprite.Sprite | None:
        """
        ファンネルから一番近い敵機（敵がいなければ一番近い爆弾）を返す
        """
        candidates = emys.sprites() if len(emys) > 0 else bombs.sprites()
        if not candidates:
            return None
        fx, fy = self.rect.center
        return min(
            candidates,
            key=lambda obj: math.hypot(obj.rect.centerx - fx, obj.rect.centery - fy),
        )


def sync_funnels(funnels: pg.sprite.Group, target_count: int):
    """
    レベルに応じた数になるようにファンネルのGroupを調整する
    引数1 funnels：ファンネルのGroup
    引数2 target_count：目標のファンネル数（レベル）
    """
    current = len(funnels)
    if current < target_count:
        for i in range(current, target_count):
            funnels.add(Funnel(i))


class Explosion(pg.sprite.Sprite):
    """
    爆発に関するクラス
    """
    def __init__(self, obj: "Bomb|Enemy", life: int):
        """
        爆弾が爆発するエフェクトを生成する
        引数1 obj：爆発するBombまたは敵機インスタンス
        引数2 life：爆発時間
        """
        super().__init__()
        img = pg.transform.rotozoom(pg.image.load("fig/explosion.gif"), 0, 0.5)
        self.imgs = [img, pg.transform.flip(img, 1, 1)]
        self.image = self.imgs[0]
        self.rect = self.image.get_rect(center=obj.rect.center)
        self.life = life

    def update(self):
        """
        爆発時間を1減算した爆発経過時間_lifeに応じて爆発画像を切り替えることで
        爆発エフェクトを表現する
        """
        self.life -= 1
        self.image = self.imgs[self.life//10%2]
        if self.life < 0:
            self.kill()


class RandomAttack(pg.sprite.Sprite):
    """
    敵をランダムに攻撃するエフェクト（落雷・レーザー）に関するクラス
    """
    def __init__(self, target: "Enemy", life: int = 15):
        """
        画面上端からターゲットの敵に向かって伸びる攻撃エフェクトを生成する
        引数1 target：攻撃対象のEnemyインスタンス
        引数2 life：表示時間（フレーム数）
        """
        super().__init__()
        self.image = pg.Surface((WIDTH, HEIGHT))
        self.image.set_colorkey((0, 0, 0))
        tx, ty = target.rect.center
        # 画面上部から敵の中心へ黄色の太いビームと白い芯を描画
        pg.draw.line(self.image, (255, 255, 0), (tx, 0), (tx, ty), 12)
        pg.draw.line(self.image, (255, 255, 255), (tx, 0), (tx, ty), 4)
        pg.draw.circle(self.image, (255, 200, 0), (tx, ty), 25)
        self.rect = self.image.get_rect()
        self.life = life

    def update(self):
        self.life -= 1
        if self.life < 0:
            self.kill()


class Enemy(pg.sprite.Sprite):
    """
    敵機に関するクラス
    画面の上下左右いずれかの端から出現し，こうかとんとある程度の距離（間合い）をとって停止する
    停止中は，こうかとんに向けて扇状に爆弾をばらまく（弾幕攻撃）
    """
    imgs = [pg.image.load(f"fig/alien{i}.png") for i in range(1, 4)]
    barrage_angles = [-20, 0, +20]  # 弾幕攻撃で爆弾をばらまく角度[度]

    def __init__(self):
        super().__init__()
        self.image = pg.transform.rotozoom(random.choice(__class__.imgs), 0, 0.4)  # 小さめ
        self.rect = self.image.get_rect()
        self.rect.center = __class__.random_edge_position()
        self.target = self.rect.center  # 目標位置（set_enemy_targets関数で毎フレーム更新）
        self.x, self.y = float(self.rect.centerx), float(self.rect.centery)  # 小数の移動量を蓄積するための正確な座標
        self.keep_dist = random.randint(200, 300)  # こうかとんとの間合い
        self.speed = 2
        self.state = "move"  # 移動状態or停止状態
        self.interval = random.randint(100, 200)  # 弾幕攻撃のインターバル

    @staticmethod
    def random_edge_position() -> tuple[int, int]:
        """
        画面の上下左右いずれかの端のランダムな座標を返す
        戻り値：出現位置の座標タプル
        """
        side = random.choice(["top", "bottom", "left", "right"])
        if side == "top":
            return random.randint(0, WIDTH), 0
        if side == "bottom":
            return random.randint(0, WIDTH), HEIGHT
        if side == "left":
            return 0, random.randint(0, HEIGHT)
        return WIDTH, random.randint(0, HEIGHT)

    def set_target(self, x: float, y: float):
        """
        目標位置を設定する（画面外にはみ出さないように画面内に収める）
        引数1 x：目標位置の横座標
        引数2 y：目標位置の縦座標
        """
        margin = 30
        self.target = (min(max(int(x), margin), WIDTH-margin), min(max(int(y), margin), HEIGHT-margin))

    def gen_barrage(self, bird: Bird) -> list[Bomb]:
        """
        こうかとんに向けて扇状にばらまく爆弾（弾幕）を生成する
        引数 bird：攻撃対象のこうかとん
        戻り値：Bombインスタンスのリスト
        """
        return [Bomb(self, bird, angle) for angle in __class__.barrage_angles]

    def update(self):
        """
        敵機を目標位置に向かって移動させる
        目標位置に到着したらstateを停止状態に，離れたら移動状態にする
        """
        dx, dy = self.target[0]-self.x, self.target[1]-self.y
        dist = math.hypot(dx, dy)
        if dist <= self.speed:
            self.x, self.y = self.target
            self.state = "stop"
        else:
            # Rectは整数しか扱えず遅い速度だと動けなくなるため，小数の座標で移動させる
            self.x += self.speed*dx/dist
            self.y += self.speed*dy/dist
            if dist > 20:  # 目標位置から大きく離れたら移動状態に戻る
                self.state = "move"
        self.rect.center = round(self.x), round(self.y)


class Score:
    """
    打ち落とした爆弾，敵機の数をスコアとして表示するクラス
    爆弾：1点
    敵機：10点
    """
    def __init__(self):
        self.font = pg.font.Font(None, 50)
        self.color = (0, 0, 255)
        self.value = 0
        self.image = self.font.render(f"Score: {self.value}", 0, self.color)
        self.rect = self.image.get_rect()
        self.rect.center = 100, HEIGHT-50

    def update(self, screen: pg.Surface):
        self.image = self.font.render(f"Score: {self.value}", 0, self.color)
        screen.blit(self.image, self.rect)


class Life:
    """
    残機数（ライフ）を表示するクラス
    """
    def __init__(self, num: int):
        """
        引数 num：初期残機数
        """
        self.num = num
        self.image = pg.Surface((40, 40))
        self.image.set_colorkey((0, 0, 0))  # 背景の黒を透過させる
        points = [
            (
                16 * math.sin(t / 100) ** 3 + 20,
                -(13 * math.cos(t / 100) - 5 * math.cos(2 * t / 100)
- 2 * math.cos(3 * t / 100) - math.cos(4 * t / 100)) + 20
            )
            for t in range(0, 628)
        ]
        pg.draw.polygon(self.image, (255, 0, 0), points)
        self.rect = self.image.get_rect()

    def update(self, screen: pg.Surface):
        for i in range(self.num):
            # 最右ハートの重心が (WIDTH - 50, HEIGHT - 50) になるように左へ並べて描画
            self.rect.center = (WIDTH - 50 - i * 50, HEIGHT - 50)
            screen.blit(self.image, self.rect)


class Upgrade:
    """
    強化1種類分の情報（名前・説明・現在の強化段階）を持つクラス
    """
    max_level = 5  # 強化段階の上限

    def __init__(self, key: str, name: str, desc: str):
        """
        引数1 key：プログラム内で強化を区別するための名前（英字）
        引数2 name：画面に表示する強化の名前
        引数3 desc：画面に表示する強化の説明
        """
        self.key = key
        self.name = name
        self.desc = desc
        self.level = 0  # 現在の強化段階（0：未強化）

    def is_max(self) -> bool:
        """
        強化段階が上限に達しているかを返す
        """
        return self.level >= __class__.max_level


class LevelUp:
    """
    スコアに応じたレベルアップと，強化の選択画面を管理するクラス
    ・スコアが next_score 以上になるとレベルアップし，ゲームを一時停止して選択画面を表示する
    ・6種類の強化からランダムに3つを表示し，1，2，3キーで1つ選ぶ
    ・選んだ強化の段階が1上がる（最大5段階）
    各強化の効果は，get_level(key) で強化段階を取得して，それぞれの担当者が実装する
    """
    # 強化の一覧（key, 表示名, 説明）：担当者が決まったら名前と説明を書き換えること
    upgrade_info = [
        ("rapid", "連射強化", "ビームの連射速度が上がる"),
        ("multi", "拡散ビーム", "ビームが扇状に広がる"),
        ("ball", "跳ね返り玉", "跳ね回る玉が出現・巨大化"),
        ("power", "ファンネル追加", "周囲を回る自動攻撃機が増える"),
        ("speed", "移動速度", "こうかとんの移動が速くなる"),
        ("life", "ランダム攻撃", "10秒ごとに敵1体を攻撃する"),
        ("guard", "防御強化", "爆弾から身を守る"),
    ]
    choice_keys = [pg.K_1, pg.K_2, pg.K_3]  # 選択に使うキー

    def __init__(self):
        self.upgrades = {key: Upgrade(key, name, desc) for key, name, desc in __class__.upgrade_info}
        self.level = 1  # こうかとんのレベル
        self.next_score = 50  # 次のレベルアップに必要なスコア
        self.choices: list[Upgrade] = []  # 選択画面に表示している強化
        self.selecting = False  # 選択画面を表示中かどうか
        self.snapshot = None  # 選択画面の背景にする，一時停止したときのゲーム画面
        self.font_l = pg.font.SysFont(JP_FONT, 60)
        self.font_m = pg.font.SysFont(JP_FONT, 30)
        self.font_s = pg.font.SysFont(JP_FONT, 22)

    def get_level(self, key: str) -> int:
        """
        指定した強化の現在の段階（0～5）を返す
        引数 key：強化の名前（"rapid"など）
        戻り値：強化段階
        """
        return self.upgrades[key].level

    def check(self, score: int, screen: pg.Surface) -> bool:
        """
        スコアがnext_score以上なら，レベルアップして選択画面を開始する
        引数1 score：現在のスコア
        引数2 screen：画面Surface（一時停止時の画面を保存するため）
        戻り値：選択画面を開始したらTrue
        """
        if self.selecting or score < self.next_score:
            return False
        candidates = [upg for upg in self.upgrades.values() if not upg.is_max()]
        if not candidates:  # すべての強化が最大段階なら，レベルアップしない
            return False
        self.level += 1
        self.next_score += 50 + 30*self.level  # レベルが上がるほど，次のレベルアップに必要なスコアが増える
        self.choices = random.sample(candidates, min(3, len(candidates)))
        self.selecting = True
        self.snapshot = screen.copy()
        return True

    def select(self, key: int) -> Upgrade | None:
        """
        押されたキーに対応する強化の段階を1上げ，選択画面を終了する
        引数 key：押されたキー（pg.K_1など）
        戻り値：選んだ強化（対応しないキーならNone）
        """
        if key not in __class__.choice_keys:
            return None
        idx = __class__.choice_keys.index(key)
        if idx >= len(self.choices):
            return None
        upg = self.choices[idx]
        upg.level += 1
        self.selecting = False
        self.choices = []
        return upg

    def draw_select(self, screen: pg.Surface):
        """
        一時停止したゲーム画面の上に，強化の選択画面を描画する
        引数 screen：画面Surface
        """
        screen.blit(self.snapshot, [0, 0])
        overlay = pg.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(160)  # 半透明の黒で暗くする
        screen.blit(overlay, [0, 0])
        title = self.font_l.render(f"LEVEL UP!  Lv.{self.level}", True, (255, 255, 0))
        screen.blit(title, title.get_rect(center=(WIDTH//2, 110)))
        card_w, card_h, gap = 300, 260, 40
        left = (WIDTH - (card_w*3 + gap*2)) // 2
        for i, upg in enumerate(self.choices):
            card = pg.Rect(left + i*(card_w+gap), 200, card_w, card_h)
            pg.draw.rect(screen, (40, 40, 80), card)
            pg.draw.rect(screen, (255, 255, 255), card, 3)
            lines = [
                (self.font_m, f"[{i+1}] {upg.name}", (255, 255, 255)),
                (self.font_m, f"Lv.{upg.level} → Lv.{upg.level+1}", (255, 200, 0)),
                (self.font_s, upg.desc, (220, 220, 220)),
            ]
            for j, (font, text, color) in enumerate(lines):
                txt = font.render(text, True, color)
                screen.blit(txt, txt.get_rect(center=(card.centerx, card.top + 50 + j*60)))
        guide = self.font_s.render("1，2，3キーで強化を選んでください", True, (255, 255, 255))
        screen.blit(guide, guide.get_rect(center=(WIDTH//2, 520)))

    def draw_status(self, screen: pg.Surface, score: int):
        """
        画面左上に，現在のレベルと次のレベルまでのスコアを表示する
        引数1 screen：画面Surface
        引数2 score：現在のスコア
        """
        rest = max(0, self.next_score - score)
        txt = self.font_s.render(f"Lv.{self.level}  次のレベルまで {rest}", True, (0, 0, 0))
        screen.blit(txt, [20, 20])


def main():
    pg.display.set_caption("こうかとんサバイバー")
    screen = pg.display.set_mode((WIDTH, HEIGHT))
    bg_img = pg.image.load("fig/bg_city.png")  # 真上から見下ろした街の背景
    score = Score()
    life = Life(3)
    levelup = LevelUp()

    bird = Bird(3, (WIDTH//2, HEIGHT//2))
    bombs = pg.sprite.Group()
    beams = pg.sprite.Group()
    balls = pg.sprite.Group()
    funnels = pg.sprite.Group()
    exps = pg.sprite.Group()
    emys = pg.sprite.Group()
    rand_atks = pg.sprite.Group()

    tmr = 0
    spawn_timer = 0  # 次の敵機出現までの経過フレーム数
    clock = pg.time.Clock()
    while True:
        if levelup.selecting:
            # 強化の選択中はゲームを一時停止し，1，2，3キーの入力だけを受け付ける
            for event in pg.event.get():
                if event.type == pg.QUIT:
                    return 0
                if event.type == pg.KEYDOWN:
                    levelup.select(event.key)
            if levelup.selecting:
                levelup.draw_select(screen)
                pg.display.update()
            clock.tick(50)
            continue

        key_lst = pg.key.get_pressed()
        for event in pg.event.get():
            if event.type == pg.QUIT:
                return 0
            if event.type == pg.KEYDOWN and event.key == pg.K_SPACE:
                beams.add(Beam.gen_spread(bird, levelup.get_level("multi")))
        screen.blit(bg_img, [0, 0])

        # スコアに応じた間隔・数で，画面の端から敵機を出現させる
        interval, num = calc_spawn_setting(score.value)
        spawn_timer += 1
        if spawn_timer >= interval:
            spawn_timer = 0
            for _ in range(num):
                emys.add(Enemy())

        # レベルが上がっていて，まだ玉が出ていなければ生成する
        ball_lv = levelup.get_level("ball")
        if ball_lv > 0 and len(balls) == 0:
            balls.add(BoundBall(bird, ball_lv))

        set_enemy_targets(emys, bird)  # 敵機の目標位置（間合い or 包囲の円周上）を更新
        for emy in emys:
            if emy.state == "stop" and tmr%emy.interval == 0:
                # 敵機が停止状態のとき，intervalに応じて弾幕攻撃
                bombs.add(emy.gen_barrage(bird))
        # ランダム攻撃（life）の強化段階が1以上のとき，500フレームごとに敵機1体を攻撃
        if levelup.get_level("life") > 0 and tmr > 0 and tmr % 500 == 0 and len(emys) > 0:
            target_emy = random.choice(emys.sprites())
            rand_atks.add(RandomAttack(target_emy))
            exps.add(Explosion(target_emy, 100))
            target_emy.kill()
            score.value += 10

        for emy in pg.sprite.groupcollide(emys, beams, True, True).keys():  # ビームと衝突した敵機リスト
            exps.add(Explosion(emy, 100))  # 爆発エフェクト
            score.value += 10  # 10点アップ
            bird.change_img(6, screen)  # こうかとん喜びエフェクト

        for bomb in pg.sprite.groupcollide(bombs, beams, True, True).keys():  # ビームと衝突した爆弾リスト
            exps.add(Explosion(bomb, 50))  # 爆発エフェクト
            score.value += 1  # 1点アップ

        # 玉と敵機・爆弾の衝突判定（玉自体は消えないので dokill=False）
        for emy in pg.sprite.groupcollide(emys, balls, True, False).keys():
            exps.add(Explosion(emy, 100))
            score.value += 10
            bird.change_img(6, screen)

        for bomb in pg.sprite.groupcollide(bombs, balls, True, False).keys():
            exps.add(Explosion(bomb, 50))
            score.value += 1

        for bomb in pg.sprite.spritecollide(bird, bombs, True):  # こうかとんと衝突した爆弾リスト
            exps.add(Explosion(bomb, 50))  # 爆発エフェクト
            life.num -= 1  # 残機を1減らす
            if life.num <= 0:
                bird.change_img(8, screen)  # こうかとん悲しみエフェクト
                score.update(screen)
                life.update(screen)
                pg.display.update()
                time.sleep(2)
                return

        bird.update(key_lst, screen)
        funnel_level = levelup.get_level("power")
        sync_funnels(funnels, funnel_level)
        funnels.update(bird, funnel_level, tmr, funnel_level, emys, bombs, beams)
        funnels.draw(screen)
        beams.update()
        beams.draw(screen)
        balls.update(ball_lv)
        balls.draw(screen)
        emys.update()
        emys.draw(screen)
        bombs.update()
        bombs.draw(screen)
        exps.update()
        exps.draw(screen)
        rand_atks.update()
        rand_atks.draw(screen)
        score.update(screen)
        life.update(screen)
        levelup.draw_status(screen, score.value)
        levelup.check(score.value, screen)  # スコアが一定量を超えたらレベルアップ（次のフレームから選択画面）
        pg.display.update()
        tmr += 1
        clock.tick(50)


if __name__ == "__main__":
    pg.init()
    main()
    pg.quit()
    sys.exit()