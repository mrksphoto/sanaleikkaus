<?php
// Sanaleikkaus: valintojen tallennus projektikansioon. Ei tietokantaa, ei kirjautumista.
// Projektin tunniste (arvaamaton kansionimi) on avain tallentamiseen, hallinta-avain lukemiseen.
header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
function out($code, $data) { http_response_code($code); echo json_encode($data, JSON_UNESCAPED_UNICODE); exit; }

$p = $_GET['p'] ?? '';
$a = $_GET['a'] ?? '';
if (!preg_match('/^[a-z0-9][a-z0-9-]{5,80}$/', $p)) out(400, ['virhe' => 'projekti']);
$dir = __DIR__ . '/p/' . $p;
if (!is_file($dir . '/data.json')) out(404, ['virhe' => 'projektia ei ole']);
$store = $dir . '/tallennukset';

if ($a === 'save') {
    $raw = file_get_contents('php://input');
    if (strlen($raw) > 300000) out(413, ['virhe' => 'liian suuri']);
    $d = json_decode($raw, true);
    if (!is_array($d) || !isset($d['sel']) || !is_array($d['sel'])) out(400, ['virhe' => 'sisältö']);
    $client = $d['client'] ?? '';
    if (!preg_match('/^[a-z0-9]{12,32}$/', $client)) out(400, ['virhe' => 'tunniste']);
    if (!is_dir($store)) { mkdir($store, 0755); file_put_contents($store . '/index.html', ''); }
    $rec = [
        'client' => $client,
        'who' => mb_substr(trim((string)($d['who'] ?? '')), 0, 60),
        'time' => gmdate('c'),
        'submitted' => !empty($d['submitted']),
        'secs' => (float)($d['secs'] ?? 0),
        'sel' => $d['sel'],
        'segments' => is_array($d['segments'] ?? null) ? $d['segments'] : [],
        'name' => (string)($d['name'] ?? ''),
        'fps' => (int)($d['fps'] ?? 25),
    ];
    $file = $client . ($rec['submitted'] ? '-' . gmdate('Ymd-His') : '') . '.json';
    if (!is_file($store . '/' . $file) && count(glob($store . '/*.json')) >= 300) out(507, ['virhe' => 'täynnä']);
    file_put_contents($store . '/' . $file, json_encode($rec, JSON_UNESCAPED_UNICODE), LOCK_EX);
    out(200, ['ok' => true, 'file' => $file]);
}

// Lukeminen vaatii hallinta-avaimen (avain.php palauttaa sen; selaimelle tiedosto näyttää tyhjää).
$key = is_file($dir . '/avain.php') ? (string)(include $dir . '/avain.php') : '';
if ($key === '' || !hash_equals($key, (string)($_GET['k'] ?? ''))) out(403, ['virhe' => 'avain']);

if ($a === 'list') {
    $list = [];
    foreach (glob($store . '/*.json') ?: [] as $f) {
        $r = json_decode(file_get_contents($f), true);
        if (!is_array($r)) continue;
        $list[] = ['file' => basename($f), 'who' => $r['who'], 'time' => $r['time'], 'submitted' => $r['submitted'],
                   'secs' => $r['secs'], 'count' => count($r['sel'])];
    }
    usort($list, fn($x, $y) => strcmp($y['time'], $x['time']));
    out(200, ['saves' => $list]);
}
if ($a === 'get' || $a === 'leikkaus') {
    $f = $_GET['f'] ?? '';
    if (!preg_match('/^[a-z0-9-]+\.json$/', $f) || !is_file($store . '/' . $f)) out(404, ['virhe' => 'tallennusta ei ole']);
    $r = json_decode(file_get_contents($store . '/' . $f), true);
    if ($a === 'get') out(200, $r);
    out(200, ['name' => $r['name'], 'fps' => $r['fps'], 'who' => $r['who'], 'time' => $r['time'], 'segments' => $r['segments']]);
}
out(400, ['virhe' => 'toiminto']);
