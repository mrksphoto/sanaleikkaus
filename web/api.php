<?php
// Sanaleikkaus: projektien ja valintojen tallennus tiedostoihin. Ei tietokantaa, ei kirjautumista.
//   Pääavain (paaavain.php, vain omalla koneella): projektin luonti.
//   Hallinta-avain (p/<projekti>/avain.php): tallennusten luku, henkilölinkkien luonti, äänen lataus.
//   Henkilölinkki (u=...): oman valinnan luku ja tallennus kaikilla laitteilla.
//   Pelkkä projektilinkki: tallennus selainkohtaisesti (ei lukua).
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
function out($code, $data) { http_response_code($code); echo json_encode($data, JSON_UNESCAPED_UNICODE); exit; }
function slug($s) { $s = strtr(mb_strtolower($s), ['ä' => 'a', 'ö' => 'o', 'å' => 'a']); return substr(trim(preg_replace('/[^a-z0-9]+/', '-', $s), '-'), 0, 30) ?: 'x'; }
function keyfile($f) { return is_file($f) ? (string)(include $f) : ''; }
// Käyttäjälista on .php-tiedostossa, jonka ensimmäinen rivi lopettaa suorituksen: selain ei saa sisältöä näkyviin.
function readusers($f) { if (!is_file($f)) return []; $t = file_get_contents($f); $r = json_decode(substr($t, strpos($t, "\n") + 1), true); return is_array($r) ? $r : []; }
function writeusers($f, $u) { file_put_contents($f, "<?php exit; ?>\n" . json_encode($u, JSON_UNESCAPED_UNICODE), LOCK_EX); }
function readj($f) { $r = is_file($f) ? json_decode(file_get_contents($f), true) : null; return is_array($r) ? $r : null; }

$a = $_GET['a'] ?? '';
$root = __DIR__ . '/p';

// --- Projektin luonti (pääavain) ---
if ($a === 'create') {
    $master = keyfile(__DIR__ . '/paaavain.php');
    if ($master === '' || !hash_equals($master, (string)($_SERVER['HTTP_X_PAAAVAIN'] ?? ''))) out(403, ['virhe' => 'pääavain']);
    $raw = file_get_contents('php://input');
    $d = json_decode($raw, true);
    if (!is_array($d) || !isset($d['items'], $d['clips'])) out(400, ['virhe' => 'data.json']);
    $pid = slug((string)($d['name'] ?? 'projekti')) . '-' . bin2hex(random_bytes(5));
    $key = rtrim(strtr(base64_encode(random_bytes(18)), '+/', '-_'), '=');
    if (!is_dir($root)) mkdir($root, 0755);
    mkdir("$root/$pid", 0755);
    file_put_contents("$root/$pid/data.json", $raw);
    file_put_contents("$root/$pid/avain.php", '<?php return ' . var_export($key, true) . ";\n");
    out(200, ['p' => $pid, 'admin' => $key]);
}

$p = $_GET['p'] ?? '';
if (!preg_match('/^[a-z0-9][a-z0-9-]{5,80}$/', $p)) out(400, ['virhe' => 'projekti']);
$dir = "$root/$p";
if (!is_file("$dir/data.json")) out(404, ['virhe' => 'projektia ei ole']);
$store = "$dir/tallennukset";
$users = readusers("$dir/kayttajat.php");
$key = keyfile("$dir/avain.php");
$isAdmin = $key !== '' && hash_equals($key, (string)($_GET['k'] ?? ''));
$u = $_GET['u'] ?? '';
if ($u !== '' && !isset($users[$u])) out(403, ['virhe' => 'linkki ei kelpaa']);

// --- Tallennus (henkilölinkki tai selainkohtainen) ---
if ($a === 'save') {
    $raw = file_get_contents('php://input');
    if (strlen($raw) > 300000) out(413, ['virhe' => 'liian suuri']);
    $d = json_decode($raw, true);
    if (!is_array($d) || !isset($d['sel']) || !is_array($d['sel'])) out(400, ['virhe' => 'sisältö']);
    if ($u !== '') { $id = 'u-' . $u; $who = $users[$u]['name']; }
    else {
        $client = $d['client'] ?? '';
        if (!preg_match('/^[a-z0-9]{12,32}$/', $client)) out(400, ['virhe' => 'tunniste']);
        $id = $client; $who = mb_substr(trim((string)($d['who'] ?? '')), 0, 60);
    }
    if (!is_dir($store)) { mkdir($store, 0755); file_put_contents("$store/index.html", ''); }
    $prev = readj("$store/$id.json");
    $rev = $prev['rev'] ?? 0;
    // Toinen laite on tallentanut välissä: ei ylikirjoiteta, ellei pyydetä
    if ($u !== '' && $prev && empty($d['force']) && (int)($d['rev'] ?? -1) !== $rev) out(409, ['virhe' => 'uudempi versio', 'rev' => $rev, 'time' => $prev['time']]);
    $rec = ['id' => $id, 'user' => $u, 'who' => $who, 'time' => gmdate('c'), 'rev' => $rev + 1,
            'submitted' => !empty($d['submitted']), 'secs' => (float)($d['secs'] ?? 0), 'sel' => $d['sel'],
            'segments' => is_array($d['segments'] ?? null) ? $d['segments'] : [],
            'name' => (string)($d['name'] ?? ''), 'fps' => (int)($d['fps'] ?? 25)];
    if (!$prev && count(glob("$store/*.json")) >= 300) out(507, ['virhe' => 'täynnä']);
    $json = json_encode($rec, JSON_UNESCAPED_UNICODE);
    file_put_contents("$store/$id.json", $json, LOCK_EX);
    if ($rec['submitted']) file_put_contents("$store/$id-" . gmdate('Ymd-His') . '.json', $json, LOCK_EX);
    out(200, ['ok' => true, 'rev' => $rec['rev'], 'time' => $rec['time']]);
}
// --- Oman valinnan luku henkilölinkillä ---
if ($a === 'load') {
    if ($u === '') out(403, ['virhe' => 'linkki']);
    $r = readj("$store/u-$u.json");
    out(200, ['name' => $users[$u]['name'], 'sel' => $r['sel'] ?? [], 'rev' => $r['rev'] ?? 0, 'time' => $r['time'] ?? null]);
}

// --- Tästä eteenpäin hallinta-avain ---
if (!$isAdmin) out(403, ['virhe' => 'avain']);

if ($a === 'adduser') {
    $name = mb_substr(trim((string)($_GET['name'] ?? '')), 0, 60);
    if ($name === '') out(400, ['virhe' => 'nimi']);
    if (count($users) >= 50) out(507, ['virhe' => 'täynnä']);
    $uid = slug($name) . '-' . bin2hex(random_bytes(3));
    $users[$uid] = ['name' => $name, 'created' => gmdate('c')];
    writeusers("$dir/kayttajat.php", $users);
    out(200, ['u' => $uid, 'name' => $name]);
}
if ($a === 'list') {
    $list = [];
    foreach (glob("$store/*.json") ?: [] as $f) {
        $r = readj($f); if (!$r) continue;
        $snap = basename($f, '.json') !== $r['id'];
        if ($r['submitted'] && !$snap) continue;      // lähetetystä näytetään tallennettu kopio, ei kaksoisriviä
        $list[] = ['file' => basename($f), 'who' => $r['who'], 'user' => $r['user'] ?? '', 'time' => $r['time'],
                   'submitted' => $r['submitted'], 'secs' => $r['secs'], 'count' => count($r['sel'])];
    }
    usort($list, fn($x, $y) => strcmp($y['time'], $x['time']));
    $ul = [];
    foreach ($users as $id => $v) $ul[] = ['u' => $id, 'name' => $v['name']];
    out(200, ['saves' => $list, 'users' => $ul]);
}
if ($a === 'get' || $a === 'leikkaus') {
    $f = $_GET['f'] ?? '';
    if (!preg_match('/^[a-z0-9-]+\.json$/', $f) || !($r = readj("$store/$f"))) out(404, ['virhe' => 'tallennusta ei ole']);
    if ($a === 'get') out(200, $r);
    out(200, ['name' => $r['name'], 'fps' => $r['fps'], 'who' => $r['who'], 'time' => $r['time'], 'segments' => $r['segments']]);
}
// Äänitiedoston lataus paloina (part=0 aloittaa alusta)
if ($a === 'audio') {
    $ext = $_GET['ext'] ?? 'm4a';
    if (!in_array($ext, ['m4a', 'mp3', 'mp4', 'wav'], true)) out(400, ['virhe' => 'tiedostomuoto']);
    $chunk = file_get_contents('php://input');
    if (strlen($chunk) > 8 * 1024 * 1024) out(413, ['virhe' => 'liian suuri pala']);
    $f = "$dir/audio.$ext";
    if ((int)($_GET['part'] ?? 0) === 0) file_put_contents($f, $chunk, LOCK_EX); else file_put_contents($f, $chunk, FILE_APPEND | LOCK_EX);
    if (filesize($f) > 500 * 1024 * 1024) { unlink($f); out(413, ['virhe' => 'liian suuri']); }
    out(200, ['ok' => true, 'bytes' => filesize($f)]);
}
out(400, ['virhe' => 'toiminto']);
