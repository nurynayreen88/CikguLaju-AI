"""Candidate, not wired into production. Preserve exact signed source and Bank Asal only."""
from hashlib import sha256
import json

SPEC = {'bank': 'Bank Asal', 'source_sha256': '7984d6e36fffcc71f9ff000871d985477e3713f803e17b1ff2b586e96d992571', 'candidates': {'A-002': {'fingerprint': 'bc327aa5273608cfb15711da60bce50fd244d999ab9d2190cdb2ccb9bbca0216', 'sk': '2.1', 'sp': '2.1.1', 'criteria': 'Murid mengajuk sekurang-kurangnya tiga bunyi persekitaran yang dapat dikenal pasti.', 'title': 'Ajuk Bunyi Persekitaran'}, 'A-003': {'fingerprint': '81007b2ddb7668ec745531fffb4186d7ca4ed8ea552ab1cce8134a0fa5fe663c', 'sk': '3.1', 'sp': '3.1.1', 'criteria': 'Murid mengenal pasti sekurang-kurangnya empat daripada lima simbol atau abjad.', 'title': 'Kenal Simbol dan Abjad'}, 'A-004': {'fingerprint': '4ee35e6545fef221866d70e4d859abb7e91857c2c0d29bc122bcd9b8e63f4371', 'sk': '4.1', 'sp': '4.1.1', 'criteria': 'Murid melakar sekurang-kurangnya dua bentuk atau corak yang jelas.', 'title': 'Melakar Bentuk dan Corak'}, 'B-002': {'fingerprint': 'c5417a52c255999c08ac8f762aba28a13cd5f51cb473f7db1e6dc17300edc353', 'sk': '2.1', 'sp': '2.1.1', 'criteria': 'Murid mengajuk sekurang-kurangnya tiga bunyi persekitaran yang dapat dikenal pasti.', 'title': 'Ajuk Bunyi Persekitaran'}, 'B-003': {'fingerprint': '8a380d0ba9b57f86ec379a057811909a1c5968cdea181262229cc475a433325a', 'sk': '3.1', 'sp': '3.1.1', 'criteria': 'Murid mengenal pasti sekurang-kurangnya empat daripada lima simbol atau abjad.', 'title': 'Kenal Simbol dan Abjad'}, 'B-004': {'fingerprint': '0bbc3f0860e4863bb06fa6f80617e0dcc1a653ba245b82b8933d4cd0341fd1f0', 'sk': '4.1', 'sp': '4.1.1', 'criteria': 'Murid melakar sekurang-kurangnya dua bentuk atau corak yang jelas.', 'title': 'Melakar Bentuk dan Corak'}}}

ACT = {
2: [
 ('Guru mainkan tiga bunyi: hujan, ketukan pintu dan wisel. Murid padankan setiap bunyi dengan gambar.',
  'Guru ajuk bunyi hujan, kemudian murid cuba mengajuknya dengan suara yang sesuai.'),
 ('Murid ambil tiga kad bunyi dan bergilir mengajuk satu demi satu tanpa menunjukkan kad.',
  'Rakan meneka setiap bunyi. Jika tersalah tekaan, murid ubah kelajuan atau panjang bunyi dan cuba lagi.'),
 ('Secara individu, murid ajuk tiga bunyi daripada tiga kad rawak tanpa menamakan sumber.',
  'Guru rekod bunyi yang dapat dikenal pasti dan beri satu petunjuk khusus bagi bunyi yang belum jelas.')],
3: [
 ('Guru tunjuk A, B dan satu simbol anak panah. Murid sebut nama huruf dan bezakan simbol daripada huruf.',
  'Guru tambah dua kad simbol atau abjad, kemudian murid tunjuk satu kad mengikut nama yang disebut.'),
 ('Murid memadankan lima kad visual dengan kad nama yang dibacakan guru.',
  'Rakan menukar susunan kad. Murid menyemak satu padanan dengan menyebut nama kad dan menerangkan petunjuk pada bentuknya.'),
 ('Guru tunjuk lima kad dalam susunan baharu. Murid menyebut atau menamakan setiap simbol atau abjad secara individu.',
  'Guru tanda sekurang-kurangnya empat daripada lima item tepat; murid ulang satu item yang masih keliru.')],
4: [
 ('Guru tunjuk cara melakar bulatan mengikut satu arah dan segi tiga mengikut tiga sisi.',
  'Murid ikut gerak tangan guru di udara, kemudian cuba sekali dalam dua ruang berasingan.'),
 ('Murid surih bulatan dan segi tiga, kemudian tiru setiap bentuk di sebelah contoh.',
  'Murid lengkapkan susunan selang-seli dua bentuk; rakan sebut bentuk yang menyusul untuk menyemak.'),
 ('Secara individu, murid memilih dan melakar sekurang-kurangnya dua bentuk atau corak dalam ruang kosong.',
  'Murid tunjuk arah lakaran kepada guru. Guru semak dua hasil yang jelas dan bimbing bentuk yang belum lengkap.')],
}

def apply(bank, source_sha, group, number, original):
    if bank != SPEC['bank'] or source_sha != SPEC['source_sha256'] or number not in ACT or group not in ('A','B'):
        return original
    expected = SPEC['candidates'].get(f'{group}-{number:03d}', {})
    raw = json.dumps(original, ensure_ascii=False, sort_keys=True, separators=(',',':')).encode()
    if sha256(raw).hexdigest() != expected.get('fingerprint'):
        return original
    return {**original, 'activities': [f'1. {a}\n2. {b}' for a,b in ACT[number]]}
