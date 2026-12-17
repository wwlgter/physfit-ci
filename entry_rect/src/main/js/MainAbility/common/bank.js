/**
 * 题库加载器（全回调式，无 Promise）
 *
 * 两个题库：
 *   rawfile/shards/zk/manifest.json  （中考 1500 题）
 *   rawfile/shards/gk/manifest.json  （高考 2000 题）
 * 每片 30 题，约 13KB。大文件不进 JS 堆（512KB 限制），
 * 每次只把需要的几十题拉进来。
 */
import { readRaw, readAll } from './file';
import { getCfg } from './store';

var manifests = {};

var MODULES = {
    zk: ['力学', '电学', '热学', '光学', '声学', '能源'],
    gk: ['力学', '电磁学', '热学', '光学', '近代物理', '实验']
};

var RATIO = {
    zk: { '力学': 0.34, '电学': 0.27, '热学': 0.17, '光学': 0.13, '声学': 0.06, '能源': 0.03 },
    gk: { '力学': 0.30, '电磁学': 0.325, '热学': 0.10, '光学': 0.10, '近代物理': 0.10, '实验': 0.075 }
};

/** 读文件并解析 JSON；分块拼接失败时改用整读重试（4KB 切块可能切断中文） */
function readJson(path, cb) {
    readRaw(path, function (err, text) {
        if (!err && text) {
            var v = null;
            try { v = JSON.parse(text); } catch (e) { v = null; }
            if (v !== null) { cb(null, v); return; }
        }
        readAll(path, function (err2, text2) {
            if (err2 || !text2) { cb(err2 || -1, null); return; }
            var v2 = null;
            try { v2 = JSON.parse(text2); } catch (e2) { v2 = null; }
            if (v2 === null) { cb(-2, null); return; }
            cb(null, v2);
        });
    });
}

function randInt(n) {
    return Math.floor(Math.random() * n);
}

function shuffle(arr) {
    var a = arr.slice();
    for (var i = a.length - 1; i > 0; i--) {
        var j = randInt(i + 1);
        var t = a[i]; a[i] = a[j]; a[j] = t;
    }
    return a;
}

/** 表盘屏幕小：超长文字先截断，避免撑破固定高度而重叠 */
function clip(s, n) {
    s = (s === null || s === undefined) ? '' : ('' + s);
    if (s.length <= n) { return s; }
    return s.substring(0, n - 1) + '…';
}

/** 选项随机重排，并同步正确答案下标 */
function normalize(q) {
    var opts = q.o;
    var ans = q.a;
    var order = [];
    var i;
    for (i = 0; i < opts.length; i++) { order.push(i); }
    order = shuffle(order);

    var newOpts = [];
    var newAns = 0;
    for (i = 0; i < order.length; i++) {
        newOpts.push(clip(opts[order[i]], 20));
        if (order[i] === ans) { newAns = i; }
    }
    return {
        stem: clip(q.s, 66),
        options: newOpts,
        answer: newAns,
        material: clip(q.m || '', 44),
        explain: clip(q.e || '', 120),
        knowledge: clip(q.k || '', 8),
        tag: clip(q.g || '物理', 4)
    };
}

/** 按模块配比把一局题数拆成整数份额（最大余数法） */
function quotas(mode, need) {
    var mods = MODULES[mode];
    var ratio = RATIO[mode];
    var counts = {};
    var frac = [];
    var used = 0;
    var i;
    for (i = 0; i < mods.length; i++) {
        var m = mods[i];
        var exact = (ratio[m] || 0) * need;
        var base = Math.floor(exact);
        counts[m] = base;
        used += base;
        frac.push({ mod: m, f: exact - base, idx: i });
    }
    frac.sort(function (a, b) {
        if (b.f !== a.f) { return b.f - a.f; }
        return a.idx - b.idx;
    });
    var k = 0;
    while (used < need && frac.length) {
        counts[frac[k % frac.length].mod] += 1;
        used += 1;
        k += 1;
    }
    return counts;
}

/**
 * 从题池里挑一局：按模块比例抽题，某一模块不够时用其他模块补足，
 * 保证一局题数仍然是 need。
 */
function pickBalanced(pool, need, mode) {
    var mods = MODULES[mode];
    var counts = quotas(mode, need);
    var buckets = {};
    var rest = [];
    var i;
    var k;
    for (i = 0; i < mods.length; i++) { buckets[mods[i]] = []; }

    for (i = 0; i < pool.length; i++) {
        var q = pool[i];
        if (!q || !q.o || q.o.length < 4) { continue; }
        if (buckets[q.g]) { buckets[q.g].push(q); } else { rest.push(q); }
    }

    var out = [];
    for (i = 0; i < mods.length; i++) {
        var m = mods[i];
        var arr = shuffle(buckets[m]);
        var take = counts[m] || 0;
        for (k = 0; k < arr.length; k++) {
            if (k < take) { out.push(arr[k]); } else { rest.push(arr[k]); }
        }
    }

    if (out.length < need) {
        rest = shuffle(rest);
        for (i = 0; i < rest.length && out.length < need; i++) { out.push(rest[i]); }
    }
    return shuffle(out);
}

function loadManifest(mode, cb) {
    if (manifests[mode]) { cb(null, manifests[mode]); return; }
    readJson('shards/' + mode + '/manifest.json', function (err, m) {
        if (!err && m && m.files && m.files.length) {
            manifests[mode] = m;
            cb(null, m);
        } else {
            cb(err || -1, null);
        }
    });
}

/**
 * 抽一局题目
 * @param {function} cb cb(errCode, questions[])
 */
export function drawQuestions(cb) {
    var cfg = getCfg();
    var mode = (cfg.difficulty === 'gk') ? 'gk' : 'zk';
    var need = cfg.perRound || 10;
    if (need > 30) { need = 30; }

    loadManifest(mode, function (err, m) {
        if (err || !m) { cb(-1, null); return; }

        var files = m.files;
        var start = randInt(files.length);
        var pool = [];
        var i = 0;
        var guard = 0;
        var targetPool = need * 3;
        if (targetPool < 30) { targetPool = 30; }
        if (targetPool > 120) { targetPool = 120; }

        function finish() {
            if (!pool.length) { cb(-2, null); return; }
            var picked = pickBalanced(pool, need, mode);
            pool = null;
            if (!picked.length) { cb(-3, null); return; }
            var out = [];
            for (var k = 0; k < picked.length; k++) {
                out.push(normalize(picked[k]));
            }
            cb(null, out);
        }

        function step() {
            if (pool.length >= targetPool || i >= files.length || guard > 5) {
                finish();
                return;
            }
            guard++;
            var f = files[(start + i) % files.length].f;
            i++;
            readJson('shards/' + mode + '/' + f, function (e, arr) {
                if (!e && arr && arr.length) {
                    for (var k = 0; k < arr.length; k++) { pool.push(arr[k]); }
                }
                step();
            });
        }

        step();
    });
}
