"""Redraws the Japanese picture labels (buttons, badges, headings) in English."""
import hashlib, math, struct
from PIL import Image, ImageDraw, ImageFont

# Picture sheets with Japanese labels -> sprites that identify their sprite list
SHEETS = {"RPGXCommonLocalize": {"login_nl_title", "Battle_btn_atk", "Menu"}, "RPGXLobby": {"archive_btn_change_all"},
          "RPGXGame": {"Battle_behavior1"}, "RPGXTitle": {"Cmn_attention_frm1_2"},
          "RPGXCommon": {"Header_btn_tutorial"}}
ENCODE = {4: (1, 4, None), 12: (4, 16, "compress_bc3"), 47: (4, 16, "compress_etc2_rgba")}   # Unity texture format -> pixels and bytes per cell, encoder
WHITE, GOLD, RED, PINK = ("#ffffff", "#ffffff"), ("#fff04a", "#ffa800"), ("#ff5a3c", "#d00000"), ("#ffd0f0", "#ff4fc0")
BLUE, GREEN, PURPLE, GREY = ("#d8f4ff", "#4fc3ff"), ("#d9ffd0", "#3fe060"), ("#f0d8ff", "#b060ff"), ("#b8b8b8", "#8a8a8a")
FULL = (0, 0, 1, 1)
# name -> (how, text, box as fractions of the picture, colours, angle)
#   new:  clear the box, then write        fill: paint over the box with its own background, then write
#   on:   write only                         (an empty text only clears)
#   bar:  dark strip over the old label, then write
#   (points, colour): paint that shape over the old label, then write.  "disc" = circle inside the ring
# A list of these is applied in order.
def new(t, c=GOLD, box=FULL, angle=0): return ("new", t, box, c, angle)
def fill(t, c=WHITE, box=(.1, .2, .9, .82), angle=0): return ("fill", t, box, c, angle)
def on(t, c, box): return ("on", t, box, c, 0)
def bar(t, c=WHITE, box=(0, .62, 1, 1), angle=0): return ("bar", t, box, c, angle)
def poly(t, c, box, paint, *points, angle=0): return ((points, paint), t, box, c, angle)
def disc(t, c, paint): return (("disc", paint), t, (.08, .3, .92, .7), c, 6)
HEX = ((.06, .5), (.17, .1), (.86, .1), (.895, .3), (.8, .57), (.56, .6), (.53, .74), (.1, .74))

SPEC = {
    "Header_btn_tutorial": new("NEWBIE", WHITE, (0, .66, 1, 1)), "Cmn_reflection_icon_new": new("NEW!", GOLD, FULL, 8),
    "Menu_navi_1": poly("Need something?", WHITE, (.2, .75, .91, .85), "#eeeef2", (.235, .735), (.885, .715), (.915, .855), (.2, .85)),
    "mission_title_00000": fill("MISSION LIST\nClear missions for rewards!", BLUE, (.44, .45, .68, .8)),
    "mission_title_00001": [fill("", PINK, (.345, .42, .757, .82)), poly("", PINK, FULL, "#b9b4f0", (.755, .68), (.774, .68), (.774, .815), (.755, .815)),
                            on("8th ANNIVERSARY MISSIONS\nClear Main Quest 30 (Beginner): SR Unit Ticket!", PINK, (.345, .42, .782, .84))],
    "mission_title_00002": [fill("", PINK, (.35, .42, .717, .82)), poly("", PINK, FULL, "#b9b4f0", (.716, .66), (.764, .66), (.764, .815), (.716, .815)),
                            on("NINJA DAY MISSIONS\nLog in: 22 Taima Stones + SR Gacha Ticket!", PINK, (.35, .42, .77, .84))],
    "Title_setting_sd": fill("Need something?", WHITE, (.31, .77, .77, .885)), "Battle_menu_attr_mini": new("ELEMENTS", WHITE, (0, 0, 1, .14)),
    "Quest_event_archive_btn": poly("EVENT ARCHIVE", GOLD, (.075, .3, .68, .84), "#170c14", (.055, .54), (.1, .26), (.72, .26), (.7, .86), (.1, .86)),
    "Home_raid_encount_L": new("RAID BOSS\nAPPEARED!", GOLD, FULL, 8), "Home_raid_encount": new("RAID BOSS\nAPPEARED!", GOLD, FULL, 8),
    "Dispatch_bonus": new("BONUS UNITS"), "Quest_multi_icon1": new("RAID BOSS APPEARED!", GOLD, (.18, 0, 1, 1)),
    "normalquest_multi_icon_addon_eff": new("RAID BOSS APPEARED!", RED, (.18, 0, 1, 1)),
    "Result_popup_logo3": new("TRUST MAX!!", PINK), "Result_popup_logo4": new("TRUST UP!", PINK),
    "Unit_evolution_mozi_max": fill("AWAKEN MAX", GOLD, (.2, .12, .8, .88)),
    "Battle_btn_atk": disc("ATTACK", WHITE, "#3a3a42"), "Battle_btn_atk2": disc("ATTACK", GOLD, "#8c0d0d"),
    "Eve_boss_btn": disc("BOSS", WHITE, "#8c0d0d"), "Eve_dice_btn": disc("ROLL", GOLD, "#4a3208"),
    "Unit_Success_tlp1_eff": new("SUCCESS!", RED, FULL, -14), "Unit_Success_tlp2_eff": new("GREAT\nSUCCESS!", GOLD, FULL, -14),
    "Unit_Success_tlp3_eff": new("SUPER\nSUCCESS!", ("#ffffff", "#fff04a"), FULL, -14),
    "Title_eventmapResult_popup_frm": new("MAP CLEAR!"), "Title_eventraidquest_popup_frm": new("QUEST SELECT"),
    "Title_setting_popup_frm": new("OPTIONS"), "GachaResult": new("GACHA RESULT"), "Home_campaign": new("RANKING"),
    "Title_eventmap_popup_frm": new("MAP SELECT"), "Title_eventmapautosetting_popup_frm": new("AUTO SETTINGS"),
    "Title_eventmapskip_popup_frm": new("CONFIRM SKIP"), "Title_eventgacha_popup_frm": new("REWARD LIST"), "Menu": new("MENU"),
    "Quest_top_balloon_eve": poly("EVENT ON NOW!", GOLD, (.1, .16, .9, .68), "#160404", (.05, .55), (.11, .3), (.78, .1), (.94, .22), (.8, .6), (.18, .73), angle=5),
    "Sortie_btn_battle": poly("START BATTLE", GOLD, (.12, .1, .86, .64), "#6a0505", *HEX, angle=3), "Sortie_btn_multi": poly("START BATTLE", WHITE, (.12, .1, .86, .64), "#43107a", *HEX, angle=3),
    "Home_btn_quest_on_txt": new("QUEST", WHITE, FULL, 8), "Home_re_btn_multi_txt": new("MULTI\nBATTLE", WHITE, FULL, 8),
    "event_map_top_text_mission_eff": new("EVENT\nMISSIONS", GOLD), "event_raid_button_text_eff": new("EVENT\nQUEST", PURPLE),
    "eventtop_textures_effText1": new("EVENT\nQUEST", RED), "eventtop_textures_effText3": new("EVENT\nGACHA", RED),
    "event_map_top_text_dicemap_eff": new("DICE\nMAP", GOLD), "event_map_top_text_rule_eff": new("EVENT\nRULES", BLUE),
    "eventtop_textures_effText2": new("EVENT\nRULES", BLUE), "Eve_map_top_btn_change_on": new("EVENT\nSHOP", GOLD),
    "event_map_top_text_exchange_eff": new("EVENT\nSHOP", GOLD), "event_raid_button_text_eff4": new("SHOP", GOLD),
    "event_raid_horizontal_button_text_multi_eff": new("MULTI BATTLE", PURPLE), "event_raid_horizontal_button_text_raid_eff": new("RAID CHALLENGE", PINK),
    "event_map_top_bonusunit_button_text_eff": new("BONUS\nUNITS", GREEN), "event_story_bonusunit_button_text_eff": new("BONUS\nUNITS", GOLD),
    "event_raid_button_text_eff1": new("EVENT RULES", BLUE), "event_raid_button_text_eff2": new("PROLOGUE", GREEN), "event_raid_button_text_eff3": new("EPILOGUE", GREEN),
    "Quest_eventmap_icon": new("MAP EVENT ON NOW!", GOLD, (.2, 0, 1, 1)), "Quest_eventmap_icon_eff": new("MAP EVENT ON NOW!", RED, (.2, 0, 1, 1)),
    "Eve_map_conditions_clear_title": new("CLEAR IF", GOLD), "Eve_map_conditions_Failure_title": new("FAIL IF", BLUE),
    "Quest_list_title_main_1": new("Main Quest: Part 1", WHITE, (.03, .02, 1, .7)), "Quest_list_title_main_2": new("Main Quest: Part 2", WHITE, (.03, .02, 1, .7)),
    "Quest_list_title_archive": new("Event Archive", WHITE, (.03, 0, 1, 1)), "Quest_list_title_daily": new("Daily Quest", WHITE, (.04, 0, 1, 1)),
    "Quest_list_title_event": new("Event", WHITE, (.05, 0, 1, 1)), "Quest_list_title_kessen": new("Showdown", WHITE, (.05, 0, 1, 1)),
    "Quest_list_title_arena": new("Arena", WHITE, (.06, 0, 1, 1)),
    "Eve_map_skip_ticket_btn": bar("SKIP"), "Battle_btn_item": bar("ITEMS"), "Home_raid_help": new("HELP\nREQUEST!", GOLD, FULL, 6),
    "Shop_recommend_icon": new("HOT!", RED, FULL, 6), "Shop_exchange_icon": fill("CHANGE LINEUP", GOLD, (.09, .14, .91, .62)),
    "Quest2_campaign_icon1": fill("AP COST HALVED", GOLD, (.24, .12, .95, .88)), "Quest2_campaign_icon2": fill("RAID BOSS\nRATE UP!", PURPLE, (.24, .12, .95, .88)),
    "Unit_equipment_warehouse_use_icon": new("IN USE", GOLD, (0, 0, .58, 1)), "Home_leader_icon": new("LEADER", RED, FULL, 14), "Cmn_leader_icon1": new("LEADER", RED, FULL, 14),
    "Cmn_support_icon3": new("SUPPORT\nSKILL", BLUE, FULL, 8), "Cmn_support_icon2": new("SUPPORT", BLUE, FULL, 8), "cam_unit_0001": new("SUCCESS x2", GOLD),
    "Profile_btn_application": bar("ADD\nFRIEND", WHITE, (0, .52, 1, 1)), "Profile_btn_release": bar("REMOVE\nFRIEND", WHITE, (0, .52, 1, 1)),
    "Unit_cmn_support_btn_on": bar("SUPPORT\nUNIT", WHITE, (0, .53, 1, 1)), "Unit_cmn_support_btn_off": bar("SUPPORT\nUNIT", GREY, (0, .53, 1, 1)),
    "Battle_autorematch_btn": bar("AUTO\nREMATCH", WHITE, (0, 0, 1, .56)), "cam_footer_0001": poly("CAMPAIGN!", GOLD, (.08, .14, .92, .62), "#3a0800", (.06, .22), (.93, .12), (.95, .6), (.07, .6)),
    "EventHub_Text_Stage": new("STAGE"), "EventHub_Text_SpecailMission": new("SPECIAL\nMISSIONS"), "EventHub_Text_Mileage": new("MILEAGE"),
    "EventHub_Text_Mission": new("MISSIONS"), "EventHub_Text_Coupon": new("COUPON"), "EventHub_Text_Shop": new("SHOP"), "EventHub_Text_Gacha": new("GACHA"),
    "Cmn_difficulty4_1_icon1": fill("HARD MODE", PINK), "Cmn_difficulty1_icon1": fill("BEGINNER", GREEN), "Cmn_difficulty2_icon1": fill("INTERMED.", GOLD),
    "Cmn_difficulty3_icon1": fill("ADVANCED", ("#ffb060", "#ff6a20")), "Cmn_difficulty4_2_icon1": fill("EXPERT", PINK), "Cmn_multi_icon1": fill("RAID", PURPLE),
    "Cmn_difficulty4_icon1": fill("EXPERT", PINK), "Cmn_difficulty5_icon1": fill("NETHER", ("#b0b0ff", "#6a7cff")), "Cmn_difficulty6_icon1": fill("MYTHIC", GOLD), "Cmn_difficulty7_icon1": fill("MYTHIC", GOLD),
    "Battle_raid_firstbonus": poly("FIRST FIGHT\nCOSTS 0 BP!", RED, (.1, .2, .9, .74), "#ffd21a", (.06, .35), (.22, .08), (.88, .33), (.95, .62), (.85, .82), (.1, .65), angle=-6),
    "Quest_campaign_icon1": [poly("COST", GOLD, (.37, .36, .62, .62), "#2a0c02", (.36, .36), (.6, .36), (.62, .62), (.36, .62)), poly("HALVED!", BLUE, (.34, .6, .92, .85), "#2a0c02", (.34, .62), (.92, .62), (.92, .84), (.34, .84))],
    "Quest_campaign_icon2": [poly("RAID BOSS", PURPLE, (.08, .37, .67, .64), "#2a0a08", (.08, .38), (.66, .38), (.66, .62), (.08, .62)), poly("RATE", GOLD, (.38, .6, .67, .84), "#2a0a08", (.39, .6), (.67, .6), (.67, .82), (.39, .82))],
    "Quest_reward_frm": bar("COMPLETE\nBONUS", GOLD, (.08, .33, .58, .84)),
    "Gacha2020_selectpickup_icon2": poly("CHOOSE YOUR\nPICKUP!", RED, (.1, .52, .82, .94), "#ffd9b8", (.1, .4), (.5, .4), (.52, .6), (.82, .6), (.82, .93), (.1, .93)),
    "Quest2_multi_icon1": fill("HERE!", WHITE, (.535, .12, .705, .88)), "Tx_normalquest2_multi_icon1_eff": fill("HERE!", WHITE, (.535, .12, .705, .88)),
    "Aphalf": poly("AP COST HALVED!", GOLD, (.08, .12, .94, .86), "#3a0800", (.05, .85), (.09, .22), (.9, .1), (.96, .85)), "Header_re_btn_home": bar("HIDEOUT", WHITE, (.12, .2, .86, .8)),
    "Cmn_difficulty_change_icon1": bar("NORMAL"), "Cmn_difficulty_change_icon2": bar("HARD"),
    "Home_btn_mission_on_txt_1": new("PANEL\nMISSION", WHITE), "Cmn_filter_icon1": fill("FILTER ON", GOLD, (.07, .16, .93, .84)),
    "Library_part1_capter_jump_frm": fill("PART 1", WHITE, (.06, .12, .94, .86)), "Library_part2_capter_jump_frm": fill("PART 2", WHITE, (.06, .12, .94, .86)),
    **{f"Notice_icon{i}": fill(t, WHITE, (.05, .2, .95, .82)) for i, t in enumerate(["NEWS", "IMPORTANT", "UPDATE", "MAINT.", "OTHER", "BUG", "STAFF"], 1)},
    "Eve_difficulty01_icon1": new("EASY", GREEN), "Eve_difficulty02_icon1": new("NORMAL", GOLD), "Eve_difficulty03_icon1": new("HARD", ("#ffb0a0", "#ff5040")), "Eve_difficulty04_icon1": new("EXPERT", PINK),
    "Multiply_Label": new("AP multiplier", GREEN), "Home_btn_dispatch_Txt": new("DISPATCH", GOLD), "Home_btn_present_on_txt": new("GIFTS", WHITE),
    "Home_btn_mission_on_txt_2": new("MISSIONS", WHITE), "Home_btn_info_on_txt": new("NEWS", WHITE), "Home_btn_item_on_txt": new("ITEMS", WHITE),
    "Gacha_probability_icon": new("RATE UP!", GOLD), "Cmn_mvp_icon2": fill("2nd MVP", WHITE, (.1, .16, .9, .84)),
    "Home_re_btn_reco_R18_txt": new("SCENES", PINK), "Login_date_icon": new("DAY", WHITE), "Home_re_campaign_counter_base": new("x", PINK),
    "Cmn_chr_m_attr1_mozi": new("SUPER", RED), "Cmn_chr_m_attr2_mozi": new("DEMON", BLUE), "Cmn_chr_m_attr3_mozi": new("SPIRIT", GREEN),
    "Cmn_chr_m_attr5_mozi": new("SCI", PURPLE), "Cmn_chr_m_attr4_mozi": new("NATURE", GOLD),
}
for stem, text in {"Unit_cmn_evolution_btn": "VISUAL", "Unit_cmn_favorite_btn": "FAVORITE", "Unit_profile_anim_scene_btn": "ANIM", "Unit_profile_scene_btn": "SCENE",
                   "Unit_profile_anim_cg_btn": "ANIM CG", "Profile_btn_greeting": "GREETING", "Unit_cmn_expansion_btn": "ZOOM", "Unit_cmn_sound_btn": "VOICE",
                   "Multi_boss_challenge_icon": "FIGHT", "Home_btn_change_display": "SWITCH", "Home_re_btn_custom": "CUSTOM",
                   "Home_re_btn_change_hide_display": "HIDE", "Home_re_btn_change_show_display": "SHOW"}.items():
    for end in ("", "_on", "_off", "_on_R18", "_off_R18"):
        SPEC.setdefault(stem + end, bar(text, GREY if "_off" in end else WHITE))

# Daily quest banners: black strip beside the icon; "_half" ones also carry an "AP halved" tag
for n, t in enumerate(("EXP QUEST", "SCIENCE & NATURE\nAWAKEN MATERIALS", "SPIRIT & SUPERHUMAN\nAWAKEN MATERIALS", "DEMONIC & SCIENCE\nAWAKEN MATERIALS",
                       "NATURE & SPIRIT\nAWAKEN MATERIALS", "SUPERHUMAN & DEMONIC\nAWAKEN MATERIALS", "GOLD QUEST", "SUPERHUMAN\nAWAKEN MATERIALS",
                       "DEMONIC\nAWAKEN MATERIALS", "SPIRIT\nAWAKEN MATERIALS", "NATURE\nAWAKEN MATERIALS", "SCIENCE\nAWAKEN MATERIALS"), 1):
    strip = poly(t, WHITE, (.36, .17, .93, .45), "#000000", (.315, .17), (.945, .17), (.92, .45), (.315, .45))
    SPEC[f"bnr_daily_quest_{n:05}"] = strip
    SPEC[f"bnr_daily_quest_{n:05}_half"] = [strip, poly("AP HALVED!", GOLD, (.65, .01, .97, .17), "#1a0a00", (.64, .03), (.97, .0), (.985, .19), (.64, .19))]
for n, t in {**{f"100{i}": f"+{v}" for i, v in enumerate((1, 5, 15, 30, 50, 100, 170), 1)}, "2001": "COUPON"}.items():
    SPEC["Shop_sale_icon" + n] = poly(t, GOLD, (.13, .15, .87, .72), "#0c0806", (.055, .13), (.91, .1), (.86, .73), (.15, .8), angle=4)
for n in ("2", "8", "20", "42", "72"):
    SPEC["Shop_sale_icon" + n] = poly(f"{n} EXTRA!", GOLD, (.06, .08, .92, .7), "#0c0806", (.09, .04), (.95, .17), (.9, .74), (.04, .62), angle=-6)

def font(size):
    for f in ("ariblk.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    raise RuntimeError("no bold font found on this PC")

def label(text, w, h, colours, angle):
    """Text with a black outline and a vertical colour fade, as large as fits in w x h."""
    big, best = 4, None                       # drawn 4x larger, then shrunk, for smooth edges
    a = math.radians(abs(angle))
    for size in range(90, 5, -1):
        f, edge, gap = font(size * big), max(1, round(size / 9)) * big, -size * big // 5
        box = ImageDraw.Draw(Image.new("L", (1, 1))).multiline_textbbox((0, 0), text, font=f, stroke_width=edge, spacing=gap, align="center")
        W, H = math.ceil(box[2] - box[0]) + 2, math.ceil(box[3] - box[1]) + 2
        rw, rh = W * math.cos(a) + H * math.sin(a), W * math.sin(a) + H * math.cos(a)
        if rh > h * big or w * big / rw < .7:  # letters may be squeezed up to 30%
            continue
        # one drawing gives both: ink = letters, mask = letters + outline
        ink, mask = Image.new("L", (W, H)), Image.new("L", (W, H))
        at = (1 - box[0], 1 - box[1])
        ImageDraw.Draw(mask).multiline_text(at, text, 255, f, spacing=gap, align="center", stroke_width=edge)
        ImageDraw.Draw(ink).multiline_text(at, text, 255, f, spacing=gap, align="center", stroke_width=edge, stroke_fill=0)
        fade = Image.composite(Image.new("RGB", (W, H), colours[1]), Image.new("RGB", (W, H), colours[0]), Image.linear_gradient("L").resize((W, H)))
        im = Image.composite(fade, Image.new("RGB", (W, H), "#0a0a0c"), ink)
        im.putalpha(mask)
        im = im.rotate(angle, Image.BICUBIC, expand=True)
        best = im.resize((min(w, max(1, round(im.width / big))), min(h, max(1, round(im.height / big)))), Image.LANCZOS)
        break
    if best is None:
        raise RuntimeError(f"label does not fit: {text!r} in {w}x{h}")
    return best

def draw(atlas, sprites):
    """Return the atlas with every label in SPEC redrawn. Only pixels inside those sprites change."""
    out = atlas.copy()
    for name, x, y, w, h, *_ in sprites:
        if name not in SPEC:
            continue
        s = out.crop((x, y, x + w, y + h))
        for how, text, b, colours, angle in SPEC[name] if isinstance(SPEC[name], list) else [SPEC[name]]:
            x0, y0, x1, y1 = (round(v * k) for v, k in zip(b, (w, h, w, h)))
            if how == "new":
                s.paste((0, 0, 0, 0), (x0, y0, x1, y1))
            elif how == "fill":                   # blend each row from its left edge pixel to its right edge pixel
                for r in range(y0, y1):
                    L, R = s.getpixel((x0, r)), s.getpixel((x1 - 1, r))
                    for c in range(x0, x1):
                        k = (c - x0) / max(1, x1 - 1 - x0)
                        s.putpixel((c, r), tuple(round(p + (q - p) * k) for p, q in zip(L, R)))
            elif how != "on":
                strip = Image.new("RGBA", (w * 4, h * 4))
                d = ImageDraw.Draw(strip)
                if how == "bar":
                    d.rounded_rectangle((x0 * 4, y0 * 4, x1 * 4 - 1, y1 * 4 - 1), (y1 - y0), (12, 12, 16, 255))
                elif how[0] == "disc":
                    d.ellipse((w * .28, h * .28, w * 3.72, h * 3.72), how[1])
                else:
                    d.polygon([(px * w * 4, py * h * 4) for px, py in how[0]], how[1])
                s.alpha_composite(strip.resize((w, h), Image.LANCZOS))
            if not text:
                continue
            pad = 0 if how == "new" else 1
            t = label(text, x1 - x0 - 2 * pad, y1 - y0 - 2 * pad, colours, angle)
            s.alpha_composite(t, (x0 + (x1 - x0 - t.width) // 2, y0 + (y1 - y0 - t.height) // 2))
        out.paste(s, (x, y))
    return out

def sprite_lists(env):
    """Every picture sheet's list of sprites: name -> (x, y, w, h), y counted from the top."""
    for o in env.objects:
        if o.type.name != "MonoBehaviour" or o.byte_size < 600:
            continue
        raw = o.get_raw_data()
        for p in range(28, 400, 4):
            n, q, out = struct.unpack_from("<i", raw, p)[0], p + 4, {}
            if not 3 <= n <= 3000:
                continue
            try:
                for _ in range(n):
                    l = struct.unpack_from("<i", raw, q)[0]
                    if not 1 <= l <= 80:
                        raise ValueError
                    s = raw[q + 4:q + 4 + l].decode("ascii")
                    q = (q + 7 + l) // 4 * 4
                    out[s] = struct.unpack_from("<12i", raw, q)[:4]
                    q += 48
            except (ValueError, struct.error):
                continue
            yield out
            break

def changes(src):
    """Every redrawn label as the pixel difference to the game's own picture (see pack.py)."""
    import etcpak, UnityPy, pack
    env, found = UnityPy.load(str(src)), []
    lists = list(sprite_lists(env))
    for o in env.objects:
        if o.type.name != "Texture2D":
            continue
        d = o.read()
        alone = d.m_Name in SPEC               # a picture of its own, not a sheet of sprites
        if d.m_Name not in SHEETS and not alone:
            continue
        unit, size, encoder = ENCODE[int(d.m_TextureFormat)]
        sprites = {d.m_Name: (0, 0, d.m_Width, d.m_Height)} if alone else next((s for s in lists if SHEETS[d.m_Name] <= set(s)), None)
        if sprites is None:
            raise RuntimeError(f"the sprite list of {d.m_Name} was not found, the game's UI may have changed")
        # label names are unique per sheet; only this sheet's sprites are drawn
        todo = [(n, *sprites[n]) for n in SPEC if n in sprites]
        im = d.image.convert("RGBA")
        new, raw, W, H = draw(im, todo), bytes(d.image_data), d.m_Width, d.m_Height
        flip = lambda x: x.transpose(Image.FLIP_TOP_BOTTOM)      # the game stores pictures bottom row first
        whole = flip(new)
        for name, x, y, w, h in todo:
            if unit == 4 and (x % 4 or y % 4 or (H - y - h) % 4):
                x0, y0, x1, y1 = x // 4 * 4, y // 4 * 4, -(-(x + w) // 4) * 4, -(-(y + h) // 4) * 4
            else:
                x0, y0, x1, y1 = x, y, x + w + (-w % unit), y + h + (-h % unit)
            top, cols, rows = H - y1, (x1 - x0) // unit, (y1 - y0) // unit
            old = b"".join(raw[((top // unit + r) * (W // unit) + x0 // unit) * size:][:cols * size] for r in range(rows))
            part = whole.crop((x0, top, x1, top + y1 - y0))
            if unit == 1:
                now = part.tobytes()
            else:
                enc, before = getattr(etcpak, encoder)(part.tobytes(), part.width, part.height), flip(im).crop((x0, top, x1, top + y1 - y0))
                same = lambda i: part.crop(cell(i)).tobytes() == before.crop(cell(i)).tobytes()
                cell = lambda i: (i % cols * 4, i // cols * 4, i % cols * 4 + 4, i // cols * 4 + 4)
                now = b"".join((old if same(i) else enc)[i * 16:i * 16 + 16] for i in range(cols * rows))
            if now != old:
                found.append({"sheet": d.m_Name, "sprite": "" if alone else name, "dx": x0 - x, "dy": y1 - y - h, "sw": w, "sh": h, "unit": unit, "size": size,
                              "cols": cols, "rows": rows, "was": hashlib.sha1(old).hexdigest()[:16], "diff": pack.pixels(old, now)})
    return found
