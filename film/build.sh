#!/usr/bin/env bash
# Bina filem pendek "Skuad Sungai" dengan ffmpeg sahaja (tanpa ElevenLabs).
# Guna: ./build.sh POSTER.png KLIP_BANJIR.mp4 KLIP_GERGASI_AIR.mp4
set -euo pipefail
POSTER=$1; CLIPA=$2; CLIPB=$3
HERE=$(cd "$(dirname "$0")" && pwd)
W=$HERE/work; mkdir -p "$W"; cd "$W"
FB=/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf
FM=/usr/share/fonts/opentype/inter/Inter-Medium.otf
ENC="-c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -r 24 -an"
F="format=yuv420p,setsar=1"

# 1. Pembuka: poster kabur & gelap
[ -s s01.mp4 ] || ffmpeg -nostdin -v error -y -i "$POSTER" -vf "scale=1920:1080,boxblur=18:2,eq=brightness=-0.25,
 zoompan=z='1+0.0006*on':d=120:s=1920x1080:fps=24,fade=in:0:18,fade=out:st=4.4:d=0.6,$F" $ENC s01.mp4

# 2. Poster tajuk (Ken Burns)
[ -s s02.mp4 ] || ffmpeg -nostdin -v error -y -i "$POSTER" -vf "scale=3840:2160,
 zoompan=z='1.0+0.0012*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=144:s=1920x1080:fps=24,
 fade=in:0:12,fade=out:st=5.5:d=0.5,$F" $ENC s02.mp4

# 3. Pengenalan watak (potongan dari poster 1280x720)
i=3
while IFS='|' read -r CX CY NAME POWER; do
  X0=$(( CX-400 )); [ $X0 -lt 0 ] && X0=0; [ $X0 -gt 480 ] && X0=480
  Y0=$(( CY-225 )); [ $Y0 -lt 0 ] && Y0=0; [ $Y0 -gt 270 ] && Y0=270
  if [ $X0 -lt 440 ]; then DX=12; else DX=-12; fi
  ffmpeg -nostdin -v error -y -loop 1 -t 3.5 -i "$POSTER" -vf "scale=1280:720,
   crop=800:450:x=$X0+t*$DX:y=$Y0,scale=1920:1080:flags=lanczos,
   drawbox=x=0:y=820:w=iw:h=200:color=black@0.45:t=fill,
   drawtext=fontfile=$FB:text='$NAME':fontsize=96:fontcolor=white:x=110:y=835:borderw=4:bordercolor=0x0a3d91:alpha='min(1,t*3)',
   drawtext=fontfile=$FM:text='$POWER':fontsize=48:fontcolor=0x9fe3ff:x=115:y=945:alpha='min(1,max(0,(t-0.3)*3))',
   fade=in:0:6,fade=out:st=3.2:d=0.3,$F" $ENC s0$i.mp4
  i=$((i+1))
done <<'CHARS'
340|360|ARIF|Perisai Air
610|420|MIRA|Selendang Arus
760|330|DANIAL|Ketua Skuad · Jubah Ombak
940|400|IMAN|Bola Tenaga Mata Air
CHARS

# 4. Babak 1: Raksasa Banjir (klip penuh)
ffmpeg -nostdin -v error -y -i "$CLIPA" -vf "scale=1920:1080,fade=in:0:8,fade=out:st=9.3:d=0.5,$F" $ENC s07.mp4

# 5. Kad peralihan
ffmpeg -nostdin -v error -y -ss 1.6 -i "$CLIPB" -frames:v 1 frameB.png
ffmpeg -nostdin -v error -y -loop 1 -t 3 -i frameB.png -vf "scale=1920:1080,boxblur=14:2,eq=brightness=-0.3,
 drawtext=fontfile=$FB:text='BABAK 2':fontsize=60:fontcolor=0x9fe3ff:x=(w-tw)/2:y=420,
 drawtext=fontfile=$FB:text='GERGASI AIR':fontsize=120:fontcolor=white:borderw=5:bordercolor=0x0a3d91:x=(w-tw)/2:y=500,
 fade=in:0:10,fade=out:st=2.6:d=0.4,$F" $ENC s08.mp4

# 6. Babak 2: Gergasi Air (gerak perlahan 2x)
ffmpeg -nostdin -v error -y -i "$CLIPB" -vf "setpts=2.0*PTS,scale=1920:1080,fps=24,fade=in:0:8,$F" $ENC s09.mp4

# 7. Penutup: pelangi + TAMAT
ffmpeg -nostdin -v error -y -sseof -0.1 -i "$CLIPB" -frames:v 1 frameEnd.png
ffmpeg -nostdin -v error -y -i frameEnd.png -vf "scale=3840:2160,
 zoompan=z='1+0.0008*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=168:s=1920x1080:fps=24,
 drawtext=fontfile=$FB:text='TAMAT':fontsize=150:fontcolor=white:borderw=6:bordercolor=0x0a3d91:x=(w-tw)/2:y=120:alpha='min(1,max(0,(t-1.5)*1.5))',
 fade=out:st=6.2:d=0.8,$F" $ENC s10.mp4

# 8. Kredit
ffmpeg -nostdin -v error -y -f lavfi -t 5 -i color=c=0x061a33:s=1920x1080:r=24 -vf "
 drawtext=fontfile=$FB:text='SKUAD SUNGAI':fontsize=110:fontcolor=white:x=(w-tw)/2:y=360,
 drawtext=fontfile=$FM:text='Jaga sungai kita, sungai jaga kita.':fontsize=52:fontcolor=0x9fe3ff:x=(w-tw)/2:y=520,
 drawtext=fontfile=$FM:text='Muzik & suntingan dijana sendiri, tanpa ElevenLabs':fontsize=34:fontcolor=0x7f9bbf:x=(w-tw)/2:y=680,
 fade=in:0:12,fade=out:st=4.2:d=0.8,$F" $ENC s11.mp4

ls s*.mp4 | sed "s/.*/file '&'/" > list.txt
ffmpeg -nostdin -v error -y -f concat -safe 0 -i list.txt -c copy video.mp4
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 video.mp4)

# Muzik latar + kesan bunyi (numpy)
python3 -I "$HERE/music.py" "$DUR" music.wav

# Audio asal klip banjir bermula pada 5+6+14 = 25s
ffmpeg -nostdin -v error -y -i video.mp4 -i music.wav -i "$CLIPA" -filter_complex "
 [2:a]aresample=44100,volume=0.9,afade=out:st=9.2:d=0.6,adelay=25000|25000,apad[a2];
 [1:a]volume='if(between(t,25,34.8),0.35,1)':eval=frame[mus];
 [mus][a2]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]" \
 -map 0:v -map "[a]" -c:v copy -c:a aac -b:a 192k nosubs.mp4

ffmpeg -nostdin -v error -y -i nosubs.mp4 -vf "ass=$HERE/subs.ass" -c:v libx264 -preset medium -crf 19 -pix_fmt yuv420p -c:a copy "$HERE/Skuad_Sungai_Filem.mp4"
echo "Siap: $HERE/Skuad_Sungai_Filem.mp4 ($DUR s)"
