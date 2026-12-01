#!/bin/sh
# builds the 5-sheet A1 set + checks. usage: build_meru.sh OUTDIR
set -e; O=${1:-out}; mkdir -p $O; D=$(dirname $0); S=$D/../scripts
python3 $D/meru_frame.py $O; for p in S02 S03 S04; do python3 $D/meru_details.py $O $p; done
python3 $S/export_sheet.py $O/Meru_Sanur_rangka_atap_set.pdf $O/S-01*.dxf $O/S-02*.dxf $O/S-03*.dxf $O/S-04*.dxf $O/S-05*.dxf
python3 $S/export_check.py $O/Meru_Sanur_rangka_atap_set.pdf
for f in $O/S-0*.dxf; do python3 $S/qa_text.py $f | head -4; done
python3 $S/pat_check.py $D/../assets/hatch/3body-sni.pat
