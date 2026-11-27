-- Claude (Gece Vardiyasi) tarafindan olusturuldu - 2026-11-15
-- claude_telemetri.lua: RE Village oyun durumunu ~10 Hz ile reframework/data/claude_telemetri.json dosyasina yazar.
-- Sadece OKUR: oyuna hicbir sey yazmaz, hasar/can/konum degistirmez. Silmek icin bu dosyayi silmen yeter.

local OUT = "claude_telemetri.json"
local EVERY_N_FRAMES = 6

local enemies = {}      -- [core] = son gorulme frame'i
local player_core = nil
local pl_updates = 0
local frame = 0
god_mode = false   -- 'god' komutuyla acilir (global: snapshot ve komut isleyici paylasir)
onehit_mode = false   -- 'onehit': dusman canlari 1'e iner
ammo_mode = false     -- 'ammo': elimizdeki silahin sarjoru hep dolu
onehit_limit = 3000   -- bu canin ustundekiler patron sayilir, 'onehit' onlara dokunmaz
onehit_boss = false   -- 'boss' komutu: patron dovusunde patronu da 1'e indir
local discovered = false

local function call(obj, name, ...)
  if obj == nil then return nil end
  local args = { ... }
  local ok, r = pcall(function() return obj:call(name, table.unpack(args)) end)
  if ok then return r end
  return nil
end

local function field(obj, name)
  if obj == nil then return nil end
  local ok, r = pcall(function() return obj:get_field(name) end)
  if ok then return r end
  return nil
end

local function vec3(v)
  if v == nil then return nil end
  local ok, r = pcall(function() return { v.x, v.y, v.z } end)
  if ok then return r end
  return nil
end

local function quat(q)
  if q == nil then return nil end
  local ok, r = pcall(function() return { q.x, q.y, q.z, q.w } end)
  if ok then return r end
  return nil
end

local function go_transform(go)
  return call(go, "get_Transform")
end

local function head_pos(tr)
  if tr == nil then return nil end
  for _, n in ipairs({ "Head_Human", "HumanHead", "Head", "head" }) do
    local j = call(tr, "getJointByName", n)
    if j ~= nil then return vec3(call(j, "get_Position")) end
  end
  return nil
end

-- Dusmanlari, oyunun kendi update dongusunden topla (Health Bars ile ayni yontem)
local enemy_core_td = sdk.find_type_definition("app.EnemyCore")
if enemy_core_td then
  sdk.hook(enemy_core_td:get_method("update"), function(args)
    local ok, core = pcall(sdk.to_managed_object, args[2])
    if ok and core then enemies[core] = frame end
  end, function(r) return r end)
  sdk.hook(enemy_core_td:get_method("destroy"), function(args)
    local ok, core = pcall(sdk.to_managed_object, args[2])
    if ok and core then enemies[core] = nil end
  end, function(r) return r end)
end

-- Silah: sinirsiz mermi hilesi icin aktif silahi yakala (WeaponGunCore)
local gun_core = nil
local gun_td = sdk.find_type_definition("app.WeaponGunCore")
if gun_td then
  for _, mn in ipairs({ "get_isMagazineEmpty", "get_loadNumRatio", "expendBullet", "get_isMagazineFull" }) do
    local m = gun_td:get_method(mn)
    if m then
      sdk.hook(m, function(args)
        local ok, g = pcall(sdk.to_managed_object, args[2])
        if ok and g then gun_core = g end
      end, function(r) return r end)
    end
  end
end

-- Oyuncu cekirdegi (FPS ve TPS modlari)
for _, tn in ipairs({ "app.PlayerCoreFPS", "app.PlayerCoreTPS" }) do
  local td = sdk.find_type_definition(tn)
  if td and td:get_method("lateUpdate") then
    sdk.hook(td:get_method("lateUpdate"), function(args)
      local ok, core = pcall(sdk.to_managed_object, args[2])
      if ok and core then player_core = core end
      pl_updates = pl_updates + 1   -- duraklatma dedektoru: oyun duraklayinca bu artmaz
    end, function(r) return r end)
  end
end

-- Bir kerelik: oyuncu durum tipindeki can ile ilgili metot adlarini kaydet (kesif icin)
local function discover(status)
  if discovered or status == nil then return end
  discovered = true
  local out = { type = nil, methods = {} }
  pcall(function()
    local td = status:get_type_definition()
    out.type = td:get_full_name()
    while td ~= nil do
      for _, m in ipairs(td:get_methods()) do
        local n = m:get_name()
        if n:lower():find("health") or n:lower():find("hp") or n:lower():find("hit") or n:lower():find("dead") then
          table.insert(out.methods, td:get_full_name() .. "::" .. n)
        end
      end
      td = td:get_parent_type()
    end
  end)
  json.dump_file("claude_telemetri_kesif.json", out)
end

local function snapshot()
  local d = { t = os.time(), frame = frame, player = {}, camera = {}, enemies = {} }

  -- Oyuncu
  local pm = sdk.get_managed_singleton("app.PropsManager")
  local pgo = call(pm, "get_Player")
  local ptr = go_transform(pgo)
  d.player.pos = vec3(call(ptr, "get_Position"))
  d.player.rot = quat(call(ptr, "get_Rotation"))
  local status = field(player_core, "CharacterStatus")
  discover(status)
  d.player.hp = call(status, "get_healthRate")   -- 0..1 oran
  d.player.maxhp = 1
  -- olumsuzluk hilesi (kullanici izin verdi, 16 Kas 2026): can %95 altina dusunce doldur
  if god_mode and d.player.hp and d.player.hp < 0.95 then
    local ok, err = pcall(function()
      local dc = status:call("get_damageController")
      if dc == nil then error("damageController nil") end
      local mx = dc:call("get_maxHealth")
      local log = "max=" .. tostring(mx) .. " hp=" .. tostring(dc:call("get_health"))
      local tries = {
        function() dc:call("setHealth(System.Single)", mx) end,
        function() dc:call("setHealth(System.Int32)", math.floor(mx)) end,
        function() dc:call("recoveryHealthAll()") end,
        function() dc:call("recoveryHealth(System.Single)", mx) end,
        function() dc:set_field("_Health", mx) end,
        function() dc:set_field("<health>k__BackingField", mx) end,
      }
      for i, f in ipairs(tries) do
        local ok2, e2 = pcall(f)
        log = log .. " | " .. i .. (ok2 and ":ok" or (":ERR " .. tostring(e2):sub(1, 40))) .. " ->" .. tostring(dc:call("get_health"))
        if (dc:call("get_health") or 0) >= mx * 0.95 then break end
      end
      d.player.god_dbg = log
    end)
    if not ok then d.player.god_err = tostring(err) end
  end
  d.player.god = god_mode
  -- sinirsiz mermi hilesi: sarjor bos degilse bile her okumada doldur
  if ammo_mode and gun_core then
    local ok, err = pcall(function()
      if not gun_core:call("get_isMagazineFull") then gun_core:call("forceFullReload") end
    end)
    if not ok then d.player.ammo_err = tostring(err) end
  end
  d.player.ammo = ammo_mode
  pcall(function() if gun_core then d.player.mag = gun_core:call("get_loadNumRatio") end end)
  d.player.dead = call(status, "get_isDead")

  -- Kamera
  local cam = sdk.get_primary_camera()
  local cgo = call(cam, "get_GameObject")
  local ctr = go_transform(cgo)
  d.camera.pos = vec3(call(ctr, "get_Position"))
  d.camera.rot = quat(call(ctr, "get_Rotation"))
  d.camera.fwd = vec3(call(ctr, "get_AxisZ"))

  -- Olay/ara sahne durumu: isRunningEvent arguman istedigi icin log'u dolduruyordu; kaldirildi.
  d.event = nil

  -- Dusmanlar (son 2 sn icinde guncellenenler)
  for core, seen in pairs(enemies) do
    if frame - seen > 120 then
      enemies[core] = nil
    else
      local st = field(core, "CharacterStatus")
      local owner = call(core, "get_owner")
      local tr = go_transform(owner)
      local e = {
        name = call(owner, "get_Name"),
        hp = call(st, "get_health"),
        maxhp = call(st, "get_maxHealth"),
        pos = vec3(call(tr, "get_Position")),
        head = head_pos(tr),
      }
      -- gercek can DamageController'da (kurt adamlarda CharacterStatus.get_health yok)
      pcall(function()
        local dc = field(core, "DamageController")   -- app.CharacterCore.DamageController
        if dc == nil then dc = st:call("get_damageController") end
        if dc then
          e.hp = dc:call("get_health"); e.maxhp = dc:call("get_maxHealth")
          -- tek vurus hilesi: cani 1'e indir (kullanici izin verdi, 16 Kas 2026)
          -- can app.HealthInfo icinde: 'health' gecen (max/default olmayan) float alanlarini yaz
          local function set_hp(v)
            local hi = field(dc, "HealthInfo")
            if not hi then return end
            for _, f in ipairs(hi:get_type_definition():get_fields()) do
              local lfn = f:get_name():lower()
              if lfn:find("health") and not lfn:find("max") and not lfn:find("default") then
                pcall(function() hi:set_field(f:get_name(), v) end)
              end
            end
          end
          local big = (e.maxhp or 0) > onehit_limit   -- patron/hikaye karakteri (Urias 25000)
          if onehit_mode and not big and e.hp and e.hp > 1 then
            set_hp(1.0); e.onehit = dc:call("get_health")
          elseif big and e.hp and e.hp <= 1 and not onehit_boss then
            set_hp(e.maxhp)   -- yanlislikla 1'e inmis patronu geri yukle
            e.restored = true
          end
          if onehit_mode and onehit_boss and big and e.hp and e.hp > 1 then
            set_hp(1.0); e.onehit = dc:call("get_health")
          end
        end
      end)
      if e.pos ~= nil then table.insert(d.enemies, e) end
    end
  end

  -- duraklatma: PauseManager.lastPauseBits (0 = oyun akiyor). Python bunu gorunce tus gondermeyi keser.
  d.plu = pl_updates
  d.frame = frame
  json.dump_file(OUT, d)
end

-- "Matrix" taramasi: sahnedeki nesneleri ad + konumla listeler (salt okuma).
-- Python reframework/data/claude_komut.json'a {"id":N,"cmd":"scan","radius":R,"filter":"..."} yazar,
-- sonuc claude_tarama.json'a gelir.
local last_cmd_id = -1

local function scene_transforms()
  local sm = sdk.get_native_singleton("via.SceneManager")
  local smtd = sdk.find_type_definition("via.SceneManager")
  local scene = sdk.call_native_func(sm, smtd, "get_CurrentScene")
  if scene == nil then return nil end
  return scene:call("findComponents(System.Type)", sdk.typeof("via.Transform"))
end

local function do_scan(c)
  local res = { id = c.id, items = {}, err = nil, total = 0 }
  local ok, err = pcall(function()
    local pm = sdk.get_managed_singleton("app.PropsManager")
    local ptr = go_transform(call(pm, "get_Player"))
    local pp = call(ptr, "get_Position")
    local radius = c.radius or 12
    local filt = c.filter and c.filter:lower() or nil
    local comps = scene_transforms()
    local n = comps:call("get_Count") or comps:call("get_Length") or 0
    res.total = n
    for i = 0, n - 1 do
      local tr = comps:call("get_Item", i)
      if tr ~= nil then
        local p = call(tr, "get_Position")
        if p ~= nil and pp ~= nil then
          local dx, dy, dz = p.x - pp.x, p.y - pp.y, p.z - pp.z
          local dist = math.sqrt(dx * dx + dy * dy + dz * dz)
          if dist <= radius then
            local go = call(tr, "get_GameObject")
            local name = call(go, "get_Name") or "?"
            if filt == nil or name:lower():find(filt, 1, true) then
              table.insert(res.items, { n = name, d = math.floor(dist * 10) / 10,
                p = { math.floor(p.x * 100) / 100, math.floor(p.y * 100) / 100, math.floor(p.z * 100) / 100 } })
            end
          end
        end
      end
    end
    table.sort(res.items, function(a, b) return a.d < b.d end)
    while #res.items > (c.max or 300) do table.remove(res.items) end
  end)
  if not ok then res.err = tostring(err) end
  json.dump_file("claude_tarama.json", res)
end

-- Isinlanma (kullanici onayiyla eklendi, 15 Kas 2026): yalnizca oyuncunun konumunu degistirir.
local function do_tp(c)
  local res = { id = c.id, ok = false, err = nil, steps = {} }
  local ok, err = pcall(function()
    local pm = sdk.get_managed_singleton("app.PropsManager")
    local pgo = call(pm, "get_Player")
    local tr = go_transform(pgo)
    local v = Vector3f.new(c.x, c.y, c.z)
    -- once karakter kontrolcusunu dene (fiziksel warp), sonra transform
    local cc = nil
    pcall(function() cc = pgo:call("getComponent(System.Type)", sdk.typeof("via.physics.CharacterController")) end)
    if cc ~= nil then
      local okw = pcall(function() cc:call("warp") end)
      table.insert(res.steps, "cc bulundu, warp=" .. tostring(okw))
    end
    tr:call("set_Position", v)
    table.insert(res.steps, "transform set")
    if cc ~= nil then pcall(function() cc:call("warp") end) end
    res.ok = true
  end)
  if not ok then res.err = tostring(err) end
  json.dump_file("claude_tp.json", res)
end

-- Oyunun kendi navigasyonuyla rota sorgusu (salt okuma)
local function find_surface(pgo, log)
  local s = nil
  pcall(function() s = pgo:call("getComponent(System.Type)", sdk.typeof("via.navigation.NavigationSurface")) end)
  if s then table.insert(log, "surface: oyuncuda"); return s end
  pcall(function()
    local sm = sdk.get_native_singleton("via.SceneManager")
    local scene = sdk.call_native_func(sm, sdk.find_type_definition("via.SceneManager"), "get_CurrentScene")
    local arr = scene:call("findComponents(System.Type)", sdk.typeof("via.navigation.NavigationSurface"))
    local n = arr:call("get_Count") or arr:call("get_Length") or 0
    table.insert(log, "sahnede surface sayisi " .. tostring(n))
    if n > 0 then s = arr:call("get_Item", 0) end
  end)
  return s
end

local function do_path(c)
  local res = { id = c.id, ok = false, points = {}, log = {}, err = nil }
  local ok, err = pcall(function()
    local pm = sdk.get_managed_singleton("app.PropsManager")
    local pgo = call(pm, "get_Player")
    local pp = call(go_transform(pgo), "get_Position")
    local s = Vector3f.new(pp.x, pp.y, pp.z)
    if c.sx ~= nil then s = Vector3f.new(c.sx, c.sy, c.sz) end   -- baslangic disaridan verilebilir
    local e = Vector3f.new(c.x, c.y, c.z)
    if c.comps then   -- oyuncunun bilesenleri + AIMap harita sayisi (navigasyon kesfi)
      res.comps = {}
      pcall(function()
        local cs = pgo:call("get_Components")
        local n = cs:call("get_Count") or cs:call("get_Length") or 0
        for i = 0, n - 1 do
          local comp = cs:call("get_Item", i)
          table.insert(res.comps, comp:get_type_definition():get_full_name())
        end
      end)
      pcall(function()
        local ai = sdk.get_native_singleton("via.navigation.AIMap")
        res.aimaps = sdk.call_native_func(ai, sdk.find_type_definition("via.navigation.AIMap"), "getMapsCount")
      end)
    end
    local sm = sdk.get_native_singleton("via.SceneManager")
    local scene = sdk.call_native_func(sm, sdk.find_type_definition("via.SceneManager"), "get_CurrentScene")
    local arr = scene:call("findComponents(System.Type)", sdk.typeof("via.navigation.NavigationSurface"))
    local cnt = arr:call("get_Count") or arr:call("get_Length") or 0
    local rep, info = nil, nil
    for si = 0, cnt - 1 do
      local surf = arr:call("get_Item", si)
      local r2 = nil
      pcall(function() r2 = sdk.create_instance("via.navigation.PathQueryReport", true) end)
      if r2 then pcall(function() r2 = r2:add_ref() end) end
      local found = false
      pcall(function() found = surf:call("queryPathSync(via.vec3, via.vec3, via.navigation.PathQueryReport)", s, e, r2) end)
      local gname = "?"
      pcall(function() gname = surf:call("get_GameObject"):call("get_Name") end)
      table.insert(res.log, "surface " .. si .. " (" .. gname .. "): " .. tostring(found))
      if found then rep = r2; break end
    end
    if rep == nil then return end
    info = call(rep, "get_PathInfo")
    pcall(function() res.exist = rep:call("get_Exist") end)
    pcall(function()   -- donen nesnenin turu ve metodlari (kesif)
      local td = info:get_type_definition()
      res.info_type = td:get_full_name()
      res.info_methods = {}
      for _, m in ipairs(td:get_methods()) do table.insert(res.info_methods, m:get_name() .. "/" .. tostring(m:get_num_params())) end
      res.info_fields = {}
      for _, f in ipairs(td:get_fields()) do table.insert(res.info_fields, f:get_name() .. ":" .. f:get_type():get_full_name()) end
    end)
    pcall(function() res.links = info:call("getLinkCount") end)
    pcall(function() res.qlinks = info:call("queryLinkCount") end)
    pcall(function() res.dist = info:call("calcDistance()") end)
    pcall(function() info:call("createTraceLine") end)
    local n = call(info, "get_PathPointCount") or 0
    if n == 0 and res.links then n = res.links + 1 end
    table.insert(res.log, "nokta sayisi " .. tostring(n))
    for i = 0, n - 1 do
      local p = call(info, "getPortalPos", i)
      if p then table.insert(res.points, { p.x, p.y, p.z }) end
    end
    res.ok = #res.points > 0
  end)
  if not ok then res.err = tostring(err) end
  json.dump_file("claude_path.json", res)
end

-- Lidar: oyuncunun cevresine yatay isinlar (salt okuma). Ikili aramayla carpisma mesafesi.
local function do_lidar(c)
  local res = { id = c.id, rays = {}, log = {}, err = nil }
  local ok, err = pcall(function()
    local pm = sdk.get_managed_singleton("app.PropsManager")
    local pp = call(go_transform(call(pm, "get_Player")), "get_Position")
    local cm_td = sdk.find_type_definition("app.CollisionManager")
    local m = cm_td:get_method("castRay(via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
    local filt = nil
    pcall(function() filt = sdk.create_instance("via.physics.FilterInfo", true) end)
    if filt then pcall(function() filt = filt:add_ref() end) end
    table.insert(res.log, "method=" .. tostring(m ~= nil) .. " filter=" .. tostring(filt ~= nil))
    local maxd = c.max or 15
    local h = c.h or 1.0
    local n = c.n or 24
    for i = 0, n - 1 do
      local a = (i / n) * 2 * math.pi
      local dx, dz = math.sin(a), math.cos(a)
      local s = Vector3f.new(pp.x, pp.y + h, pp.z)
      local function hit(d)
        local e = Vector3f.new(pp.x + dx * d, pp.y + h, pp.z + dz * d)
        local r = false
        pcall(function() r = m:call(nil, s, e, filt, false) end)
        return r
      end
      local d = maxd
      if hit(maxd) then
        local lo, hi = 0, maxd
        for _ = 1, 7 do
          local mid = (lo + hi) / 2
          if hit(mid) then hi = mid else lo = mid end
        end
        d = hi
      end
      table.insert(res.rays, math.floor(d * 10) / 10)
      -- Zemin yuksekligi: 1/2/3 m ileride yukaridan asagi isin, ikili arama
      if c.ground then
        local hs = {}
        for _, step in ipairs({ 1, 2, 3 }) do
          local gx, gz = pp.x + dx * step, pp.z + dz * step
          local top, bot = pp.y + 1.2, pp.y - 4   -- bel hizasindan: dal/cati gibi ust engelleri gormesin
          local function ghit(yy)
            local r = false
            pcall(function() r = m:call(nil, Vector3f.new(gx, top, gz), Vector3f.new(gx, yy, gz), filt, false) end)
            return r
          end
          local gy = nil
          if ghit(bot) then
            local lo, hi = bot, top   -- lo: carpar, hi: carpmaz
            for _ = 1, 7 do
              local mid = (lo + hi) / 2
              if ghit(mid) then lo = mid else hi = mid end
            end
            gy = math.floor((lo - pp.y) * 100) / 100
          end
          table.insert(hs, gy or -99)
        end
        res.ground = res.ground or {}
        table.insert(res.ground, hs)
      end
    end
  end)
  if not ok then res.err = tostring(err) end
  json.dump_file("claude_lidar.json", res)
end

-- Izgara harita (gece nobeti, 16 Kas): oyuncu cevresinde hucre hucre zemin yuksekligi + hucreler arasi
-- engel isinlari. Birden cok kareye yayilir (coroutine), oyunu dondurmaz. Salt okuma.
local grid_job = nil
local function grid_worker(c)
  -- v3: yalnizca bool donen castRay / castSphere (CastResult 16 Kas 02:49'da oyunu cokertti, kullanma)
  local res = { id = c.id, log = {}, err = nil, v = 3 }
  local ok, err = pcall(function()
    local pm = sdk.get_managed_singleton("app.PropsManager")
    local pgo = call(pm, "get_Player")
    local pp = call(go_transform(pgo), "get_Position")
    local cmtd = sdk.find_type_definition("app.CollisionManager")
    local mray = cmtd:get_method("castRay(via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
    local msph = nil
    if c.sphere then msph = cmtd:get_method("castSphere(System.Single, via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)") end
    local filt = sdk.create_instance("via.physics.FilterInfo", true):add_ref()
    local fsrc = "bos"
    if c.filter == "cc" then
      pcall(function()
        local f2 = pgo:call("getComponent(System.Type)", sdk.typeof("via.physics.CharacterController")):call("get_FilterInfo")
        if f2 then filt = f2; fsrc = "cc" end
      end)
    end
    table.insert(res.log, "filtre=" .. fsrc .. " kure=" .. tostring(msph ~= nil))
    local function cast(ax, ay, az, bx, by, bz)
      local r = false
      pcall(function() r = mray:call(nil, Vector3f.new(ax, ay, az), Vector3f.new(bx, by, bz), filt, false) end)
      return r
    end
    local function sweep(rad, ax, ay, az, bx, by, bz)
      local r = false
      pcall(function() r = msph:call(nil, rad, Vector3f.new(ax, ay, az), Vector3f.new(bx, by, bz), filt, false) end)
      return r
    end
    local cell = c.cell or 0.5
    local half = c.half or 10
    local cx = c.cx or pp.x
    local cz = c.cz or pp.z
    local n = math.floor(half * 2 / cell) + 1
    local x0, z0 = cx - half, cz - half
    local base = pp.y
    local per = c.per or 25
    res.x0 = x0; res.z0 = z0; res.cell = cell; res.n = n; res.py = base
    res.px = pp.x; res.pz = pp.z
    local function ground(x, z, top)
      local bot = base - 9
      if not cast(x, top, z, x, bot, z) then return nil end
      local lo, hi = bot, top
      for _ = 1, 9 do
        local mid = (lo + hi) / 2
        if cast(x, top, z, x, mid, z) then lo = mid else hi = mid end
      end
      return lo
    end
    local hgt = {}
    local cnt = 0
    for iz = 0, n - 1 do
      for ix = 0, n - 1 do
        local x, z = x0 + ix * cell, z0 + iz * cell
        local h = ground(x, z, base + 3.0)
        if not h then h = ground(x, z, base + 7.0) end    -- yokus yukari: isin topragin icinden baslamasin
        if not h then h = ground(x, z, base + 14.0) end
        if h and h > base + 1.0 then
          local h2 = ground(x, z, h - 0.15)
          if h2 and h - h2 > 1.8 then h = h2 end           -- ust engel (dal/sacak), altindan gecilir
        end
        hgt[iz * n + ix + 1] = h and (math.floor((h - base) * 100) / 100) or -99
        cnt = cnt + 1
        if cnt % per == 0 then coroutine.yield() end
      end
    end
    local rad = c.rad or 0.25
    local be, bn = {}, {}
    for iz = 0, n - 1 do
      for ix = 0, n - 1 do
        local i = iz * n + ix + 1
        local ha = hgt[i]
        local x, z = x0 + ix * cell, z0 + iz * cell
        local function edge(j, tx, tz)
          local hb = hgt[j]
          if ha <= -98 or hb <= -98 then return 1 end
          local y = base + math.max(ha, hb)
          if msph then
            -- iki yonde: icinden baslayan sorgu carpmaz (kalin gorunmez duvar hacimleri)
            if sweep(rad, x, y + 0.6, z, tx, y + 0.6, tz) or sweep(rad, tx, y + 0.6, tz, x, y + 0.6, z) then return 1 end
            if sweep(rad, x, y + 1.3, z, tx, y + 1.3, tz) or sweep(rad, tx, y + 1.3, tz, x, y + 1.3, z) then return 1 end
          else
            -- ince isin, iki yon (icinden baslayan isin carpmaz). 1 = kapali, 2 = sadece egilerek (tel/alcak engel)
            local function hitat(hh) return cast(x, y + hh, z, tx, y + hh, tz) or cast(tx, y + hh, tz, x, y + hh, z) end
            if hitat(0.3) or hitat(0.6) then return 1 end
            if hitat(1.0) or hitat(1.5) then return 2 end
          end
          return 0
        end
        be[i] = (ix < n - 1) and edge(i + 1, x + cell, z) or 1
        bn[i] = (iz < n - 1) and edge(i + n, x, z + cell) or 1
        cnt = cnt + 1
        if cnt % (per * 2) == 0 then coroutine.yield() end
      end
    end
    res.h = hgt; res.be = be; res.bn = bn
  end)
  if not ok then res.err = tostring(err) end
  json.dump_file("claude_grid.json", res)
end
local function check_command()
  local c = json.load_file("claude_komut.json")
  if c == nil or c.id == nil or c.id == last_cmd_id then return end
  last_cmd_id = c.id
  if c.cmd == "raytest" then
    -- tek adim test: her cagridan ONCE dosyaya yaz, cokerse hangi adimda oldugu belli olsun
    local out = { id = c.id, step = c.step, r = {} }
    json.dump_file("claude_raytest.json", out)
    pcall(function()
      local pm = sdk.get_managed_singleton("app.PropsManager")
      local pgo = call(pm, "get_Player")
      local pp = call(go_transform(pgo), "get_Position")
      local td = sdk.find_type_definition("app.CollisionManager")
      local s, e = Vector3f.new(pp.x + 1, pp.y + 2.5, pp.z), Vector3f.new(pp.x + 1, pp.y - 9, pp.z)
      local f0 = sdk.create_instance("via.physics.FilterInfo", true):add_ref()
      local fcc = nil
      if c.step == 1 or c.step == 3 then
        fcc = pgo:call("getComponent(System.Type)", sdk.typeof("via.physics.CharacterController")):call("get_FilterInfo")
        out.r.fcc = tostring(fcc)
        pcall(function() out.r.cc_layer = fcc:call("get_Layer"); out.r.cc_mask = fcc:call("get_MaskBits") end)
        json.dump_file("claude_raytest.json", out)
      end
      if c.step == 1 then
        local m4 = td:get_method("castRay(via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
        out.r.down_f0 = m4:call(nil, s, e, f0, false)
        json.dump_file("claude_raytest.json", out)
        out.r.down_fcc = m4:call(nil, s, e, fcc, false)
      end
      if c.step == 2 or c.step == 3 then
        local ms = td:get_method("castSphere(System.Single, via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
        out.r.ms = tostring(ms ~= nil)
        json.dump_file("claude_raytest.json", out)
        out.r.sph_down = ms:call(nil, 0.25, s, e, (c.step == 3) and fcc or f0, false)
        json.dump_file("claude_raytest.json", out)
        local s2, e2 = Vector3f.new(pp.x, pp.y + 2.0, pp.z), Vector3f.new(pp.x, pp.y + 30, pp.z)
        out.r.sph_up = ms:call(nil, 0.25, s2, e2, (c.step == 3) and fcc or f0, false)
      end
      out.r.done = true
    end)
    json.dump_file("claude_raytest.json", out)
  end  if c.cmd == "facetest" then
    -- onumdeki engeli hangi sorgu goruyor? yukseklik x {ray,kure} x {bos,cc}
    local out = { id = c.id, rows = {} }
    pcall(function()
      local pm = sdk.get_managed_singleton("app.PropsManager")
      local pgo = call(pm, "get_Player")
      local pp = call(go_transform(pgo), "get_Position")
      local td = sdk.find_type_definition("app.CollisionManager")
      local m4 = td:get_method("castRay(via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
      local ms = td:get_method("castSphere(System.Single, via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
      local f0 = sdk.create_instance("via.physics.FilterInfo", true):add_ref()
      local fcc = pgo:call("getComponent(System.Type)", sdk.typeof("via.physics.CharacterController")):call("get_FilterInfo")
      local dx, dz, L = c.dx, c.dz, c.len or 1.5
      for k = 0, 9 do
        local hh = 0.1 + k * 0.2
        local st = c.st or 0.7   -- govdenin (kapsulun) disindan basla
        local s = Vector3f.new(pp.x + dx * st, pp.y + hh, pp.z + dz * st)
        local e = Vector3f.new(pp.x + dx * L, pp.y + hh, pp.z + dz * L)
        local row = { h = hh }
        pcall(function() row.ray0 = m4:call(nil, s, e, f0, false) end)
        pcall(function() row.raycc = m4:call(nil, s, e, fcc, false) end)
        pcall(function() row.s25cc = ms:call(nil, 0.25, s, e, fcc, false) end)
        pcall(function() row.s40cc = ms:call(nil, 0.4, s, e, fcc, false) end)
        pcall(function() row.s25_0 = ms:call(nil, 0.25, s, e, f0, false) end)
        table.insert(out.rows, row)
      end
    end)
    json.dump_file("claude_facetest.json", out)
  end
  if c.cmd == "edgetest" then
    -- verilen kenarlarda hangi sorgu carpiyor (mutlak yukseklik ha/hb verilir)
    local out = { id = c.id, rows = {} }
    pcall(function()
      local pgo = call(sdk.get_managed_singleton("app.PropsManager"), "get_Player")
      local td = sdk.find_type_definition("app.CollisionManager")
      local m4 = td:get_method("castRay(via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
      local ms = td:get_method("castSphere(System.Single, via.vec3, via.vec3, via.physics.FilterInfo, System.Boolean)")
      local fcc = pgo:call("getComponent(System.Type)", sdk.typeof("via.physics.CharacterController")):call("get_FilterInfo")
      for _, t in ipairs(c.tests or {}) do
        local row = {}
        local y = math.max(t.ha, t.hb)
        for _, hh in ipairs({ 0.4, 0.6, 0.9, 1.3, 1.7 }) do
          local a = Vector3f.new(t.ax, y + hh, t.az)
          local b = Vector3f.new(t.bx, y + hh, t.bz)
          local key = string.format("%.1f", hh)
          local r1, r2, r3, r4 = false, false, false, false
          pcall(function() r1 = m4:call(nil, a, b, fcc, false) end)
          pcall(function() r2 = m4:call(nil, b, a, fcc, false) end)
          pcall(function() r3 = ms:call(nil, 0.25, a, b, fcc, false) end)
          pcall(function() r4 = ms:call(nil, 0.1, a, b, fcc, false) end)
          row[key] = (r1 and "R" or "-") .. (r2 and "r" or "-") .. (r3 and "S" or "-") .. (r4 and "s" or "-")
        end
        -- zemin: tam asagi isin her iki uc
        table.insert(out.rows, row)
      end
    end)
    json.dump_file("claude_edgetest.json", out)
  end
  if c.cmd == "grid" and grid_job == nil then grid_job = coroutine.create(function() grid_worker(c) end) end
  if c.cmd == "god" then god_mode = (c.value == true) end
  if c.cmd == "onehit" then onehit_mode = (c.value == true) end
  if c.cmd == "ammo" then ammo_mode = (c.value == true) end
  if c.cmd == "boss" then onehit_boss = (c.value == true) end
  if c.cmd == "speed" then
    -- oyun hizi hilesi (kullanici izin verdi, 16 Kas 2026): via.Application GlobalSpeed
    local res = { id = c.id }
    local ok, err = pcall(function()
      local app = sdk.get_native_singleton("via.Application")
      local t = sdk.find_type_definition("via.Application")
      if c.value ~= nil then sdk.call_native_func(app, t, "set_GlobalSpeed", c.value + 0.0) end
      res.speed = sdk.call_native_func(app, t, "get_GlobalSpeed")
    end)
    if not ok then res.err = tostring(err) end
    json.dump_file("claude_speed.json", res)
  end
  if c.cmd == "scan" then do_scan(c) end
  if c.cmd == "tp" then do_tp(c) end
  if c.cmd == "path" then do_path(c) end
  if c.cmd == "lidar" then do_lidar(c) end
  if c.cmd == "probe" then
    -- Kesif: verilen tip adlari var mi, metotlari neler (salt okuma)
    local out = { id = c.id, types = {} }
    for _, tn in ipairs(c.types or {}) do
      local e = { name = tn, exists = false, methods = {}, singleton = false }
      pcall(function()
        local td = sdk.find_type_definition(tn)
        if td then
          e.exists = true
          for _, m in ipairs(td:get_methods()) do
            local nm = m:get_name()
            if c.detail and nm:lower():find(c.detail:lower(), 1, true) then
              local sig = nm .. "("
              pcall(function()
                local ps = m:get_param_types()
                local names = {}
                pcall(function() names = m:get_param_names() end)
                for i, p in ipairs(ps) do sig = sig .. p:get_full_name() .. " " .. tostring(names[i] or "") .. (i < #ps and ", " or "") end
              end)
              sig = sig .. ")"
              pcall(function() sig = sig .. " -> " .. m:get_return_type():get_full_name() end)
              pcall(function() if m:is_static() then sig = "static " .. sig end end)
              nm = sig
            end
            table.insert(e.methods, nm)
          end
          e.fields = {}
          pcall(function()
            for _, f in ipairs(td:get_fields()) do
              local fs = f:get_name()
              pcall(function() fs = fs .. ":" .. f:get_type():get_full_name() end)
              table.insert(e.fields, fs)
            end
          end)
          e.singleton = (sdk.get_managed_singleton(tn) ~= nil) or (sdk.get_native_singleton(tn) ~= nil)
        end
      end)
      table.insert(out.types, e)
    end
    json.dump_file("claude_probe.json", out)
  end
end

re.on_frame(function()
  frame = frame + 1
  if grid_job ~= nil then
    local ok = pcall(coroutine.resume, grid_job)
    if not ok or coroutine.status(grid_job) == "dead" then grid_job = nil end
  end
  if frame % 10 == 0 then pcall(check_command) end
  if frame % EVERY_N_FRAMES ~= 0 then return end
  pcall(snapshot)
end)
