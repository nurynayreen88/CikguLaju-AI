"use strict";
/* Fill ONLY the three existing placeholders on RPT2027 PDF PAGE 1.
 * No extra cover, page insertion or source upload; original PDF source is
 * immutable and unchanged. The teacher's private profile/logo never leave
 * this first-party browser session. Layout is locked to all 56 source SHAs.
 */
(function () {
  const ROOT="/api/rpt/2027/all/";
  const PROFILE="/api/web/teacher/profile";
  const LOGO="/api/web/teacher/school-logo";
  const LAYOUT="/assets/rpt-original-cover-layout.json";
  const MAX_PDF=25*1024*1024;

  function profileText(value,max,label){
    if(typeof value!=="string")return "";
    const clean=value.replace(/[\u0000-\u001f\u007f]/g," ").trim();
    if(clean.length>max)throw Error(label+" terlalu panjang untuk muka depan asal.");
    return clean;
  }
  function fitText(ctx,value,width,height,scale){
    const maxWidth=(width-8)*scale;
    // Prefer one line in the exact original blank field. Only a long name
    // may require two lines; never silently truncate identity information.
    for(let size=16;size>=10;size--){
      ctx.font="600 "+(size*scale)+"px system-ui,'Segoe UI',Arial,sans-serif";
      if(ctx.measureText(value).width<=maxWidth)return {size,lines:[value]};
    }
    const words=value.split(/\s+/).filter(Boolean);
    for(let size=14;size>=8;size--){
      ctx.font="600 "+(size*scale)+"px system-ui,'Segoe UI',Arial,sans-serif";
      const rows=[""];
      for(const word of words){
        const row=rows.length-1,next=rows[row]?rows[row]+" "+word:word;
        if(ctx.measureText(next).width<=maxWidth){
          rows[row]=next;continue;
        }
        if(ctx.measureText(word).width>maxWidth){rows.length=3;break;}
        rows.push(word);
        if(rows.length>2)break;
      }
      if(rows.length<=2 && rows.every(row=>row && ctx.measureText(row).width<=maxWidth)
          && size*2+3<=height) return {size,lines:rows};
    }
    throw Error("Nama terlalu panjang untuk ruang muka depan asal. Ringkaskan dalam Profil Guru.");
  }
  async function textPng(value,box){
    const width=box[2]-box[0],height=box[3]-box[1],scale=2;
    if(width<200||height<22||height>35)throw Error("Ruang nama dalam RPT tidak sah.");
    const canvas=document.createElement("canvas");
    canvas.width=Math.round(width*scale);
    canvas.height=Math.round(height*scale);
    const ctx=canvas.getContext("2d");
    if(!ctx)throw Error("Pelayar tidak menyokong isian muka depan RPT.");
    ctx.clearRect(0,0,canvas.width,canvas.height);
    ctx.textBaseline="middle";
    ctx.textAlign="left";
    ctx.fillStyle="#173d37";
    const fit=fitText(ctx,value,width,height,scale);
    const y=fit.lines.length===1 ? [height/2] : [height*0.29,height*0.74];
    ctx.font="600 "+(fit.size*scale)+"px system-ui,'Segoe UI',Arial,sans-serif";
    fit.lines.forEach((line,i)=>ctx.fillText(line,4*scale,y[i]*scale));
    const blob=await new Promise(resolve=>canvas.toBlob(resolve,"image/png"));
    if(!blob || blob.type!=="image/png")throw Error("Teks profil gagal dilukis pada RPT.");
    return new Uint8Array(await blob.arrayBuffer());
  }
  function dimensionsValid(first,layout){
    const w=first.width,h=first.height;
    return Number.isFinite(w)&&Number.isFinite(h)&&
      Math.abs(w-layout.page_width)<=layout.tolerance_pt&&
      Math.abs(h-layout.page_height)<=layout.tolerance_pt&&w>h;
  }
  function boxSafe(box,w,h){
    return Array.isArray(box)&&box.length===4&&
      box.every(x=>typeof x==="number"&&Number.isFinite(x))&&
      box[0]>=0&&box[1]>=0&&box[2]<=w&&box[3]<=h&&
      box[0]<box[2]&&box[1]<box[3];
  }
  function validatedLayout(layout,key,hash){
    const fullDlp = layout?.full_standards_dlp_pdf_covers;
    const fullDlpMatch = Boolean(fullDlp&&fullDlp.source_sha256_by_subject_year?.[key]===hash);
    const rtlCompact = layout?.compact_rtl_pdf_covers;
    const rtlCompactMatch = Boolean(rtlCompact&&rtlCompact.source_sha256_by_subject_year?.[key]===hash);
    const dlpCompact = layout?.compact_dlp_pdf_covers?.[key];
    const dlpCompactMatch = Boolean(dlpCompact&&dlpCompact.source_sha256_by_subject_year?.[key]===hash);
    const languageCode = /^bahasa_melayu:/.test(key) ? "bm" : /^english:/.test(key) ? "english" : "";
    const languageCompact = layout?.[`compact_${languageCode}_pdf_covers`];
    const languageMatch = Boolean(languageCompact&&languageCompact.source_sha256_by_subject_year?.[key]===hash);
    const approvedCompact = layout?.compact_approved_pdf_covers?.[key];
    const approvedCompactMatch = Boolean(approvedCompact&&approvedCompact.source_sha256_by_subject_year?.[key]===hash);
    const compact = layout?.compact_pdf_covers;
    const compactMatch = Boolean(compact&&compact.source_sha256_by_subject_year?.[key]===hash);
    const scienceYear6 = layout?.science_year6_covers?.[key];
    const alignedScience = Boolean(scienceYear6&&scienceYear6.source_sha256_by_subject_year?.[key]===hash);
    const alignedCover = layout?.aligned_rpt_covers?.[key];
    const alignedRPT = Boolean(alignedCover&&alignedCover.source_sha256_by_subject_year?.[key]===hash);
    const dlp = /^(science|mathematics)_dlp:([2-6])$/.exec(key);
    const sjkc = /^bahasa_cina_sjkc:[2-6]$/.test(key);
    const bmSjk = /^bahasa_melayu_sjk:[2-6]$/.test(key);
    const sainsSjkc = /^sains_sjkc:[2-6]$/.test(key);
    const matematikSjkc = /^matematik_sjkc:([23])$/.exec(key);
    const integratedEnglish = /^english:[2-6]$/.test(key) &&
      layout?.english_integrated?.source_sha256_by_subject_year?.[key]===hash;
    if(integratedEnglish)layout = layout.english_integrated;
    if(matematikSjkc)layout = matematikSjkc[1] === "3" ? layout?.sjkc_matematik_year3 : layout?.sjkc_matematik;
    if(sainsSjkc)layout = layout?.sjkc_sains;
    if(bmSjk)layout = layout?.sjk_bahasa_melayu;
    if(dlp)layout = layout?.[`dlp_year${dlp[2]}`];
    if(sjkc)layout = layout?.sjkc_bahasa_cina;
    if(alignedScience)layout = scienceYear6;
    if(alignedRPT)layout = alignedCover;
    if(compactMatch)layout = compact;
    if(approvedCompactMatch)layout = approvedCompact;
    if(languageMatch)layout = languageCompact;
    if(dlpCompactMatch)layout = dlpCompact;
    if(rtlCompactMatch)layout = rtlCompact;
    if(fullDlpMatch)layout = fullDlp;
    const status = fullDlpMatch ? "FULL_STANDARDS_DLP_RPT_PDF_COVER_VERIFIED" : rtlCompactMatch ? "COMPACT_RTL_RPT_PDF_COVER_VERIFIED" : dlpCompactMatch ? "COMPACT_DLP_RPT_PDF_COVER_VERIFIED" : languageMatch ? `COMPACT_${languageCode.toUpperCase()}_RPT_PDF_COVER_VERIFIED` : approvedCompactMatch ? "COMPACT_APPROVED_RPT_PDF_COVER_VERIFIED" : compactMatch ? "COMPACT_RPT_PDF_COVER_VERIFIED" : alignedRPT ? "ALIGNED_RPT_PDF_COVER" : alignedScience ? "SCIENCE_YEAR_6_PDF_COVER" : integratedEnglish ? "ENGLISH_INTEGRATED_RPT_COVER" : matematikSjkc ? "SJKC_MATEMATIK_PDF_COVER" : sainsSjkc ? "SJKC_SAINS_PDF_COVER" : bmSjk ? "SJK_BAHASA_MELAYU_PDF_COVER" : sjkc ? "SJKC_BAHASA_CINA_PDF_COVER" : dlp ? `DLP_YEAR_${dlp[2]}_PDF_COVER` : "ORIGINAL_COVER_TEMPLATE_LOCKED_TO_56_SOURCE_PDF_SHA256";
    const count = fullDlpMatch ? 10 : rtlCompactMatch ? 10 : dlpCompactMatch ? 1 : languageMatch ? 5 : approvedCompactMatch ? 1 : compactMatch ? 31 : alignedRPT||alignedScience ? 1 : integratedEnglish ? 5 : matematikSjkc ? 1 : sainsSjkc ? 5 : bmSjk ? 5 : sjkc ? 5 : dlp ? 2 : 56;
    if(!layout||layout.version!==1||
       layout.status!==status||
       Object.keys(layout.source_sha256_by_subject_year||{}).length!==count||
       layout.source_sha256_by_subject_year[key]!==hash||
       !/^[a-f0-9]{64}$/.test(hash)||
       !Array.isArray(layout.identity_background_rgb)||
       layout.identity_background_rgb.length!==3||
       !layout.identity_background_rgb.every(x=>typeof x==="number"&&x>=0&&x<=1)){
      throw Error("Templat muka depan asal tidak sepadan dengan PDF RPT. Fail asal tidak diubah.");
    }
    if((sjkc||bmSjk||sainsSjkc||matematikSjkc)&&(!Array.isArray(layout.logo_background_rgb)||layout.logo_background_rgb.length!==3||
       !layout.logo_background_rgb.every(x=>typeof x==="number"&&x>=0&&x<=1))){
      throw Error("Warna ruang logo RPT tidak disahkan.");
    }
    for(const field of ["logo_interior_top_left","logo_image_safe_top_left",
                         "school_row_top_left","teacher_row_top_left"]){
      if(!boxSafe(layout[field],layout.page_width,layout.page_height))
        throw Error("Kedudukan ruang muka depan RPT tidak disahkan.");
    }
    return layout;
  }
  async function fillOriginalCover(doc,profile,logoBytes,layout,options={}){
    const PDF=options.PDFLib||(typeof window!=="undefined"?window.PDFLib:null);
    if(!PDF||!PDF.PDFDocument)throw Error("Modul PDF tidak tersedia.");
    const before=doc.getPageCount();
    if(before<2||before>300)throw Error("Bilangan halaman RPT tidak sah.");
    const page=doc.getPage(0),size=page.getSize();
    if(!dimensionsValid(size,layout))throw Error("Susun atur muka depan RPT tidak sepadan.");
    const school=profileText(profile?.school_name,160,"Nama sekolah");
    const teacher=profileText(profile?.display_name,100,"Nama guru");
    const fillImage=options.textPng||textPng;
    if(logoBytes){
      const image=await doc.embedPng(logoBytes);
      const interior=layout.logo_interior_top_left;
      const region=layout.logo_image_safe_top_left;
      const maxW=region[2]-region[0],maxH=region[3]-region[1];
      const scale=Math.min(maxW/image.width,maxH/image.height);
      if(!Number.isFinite(scale)||scale<=0)throw Error("Dimensi logo tidak sah.");
      const width=image.width*scale,height=image.height*scale;
      // Cover only the words "LOGO SEKOLAH" inside its original frame,
      // leaving all four outer frame lines entirely untouched.
      page.drawRectangle({x:interior[0],y:size.height-interior[3],
        width:interior[2]-interior[0],height:interior[3]-interior[1],
        color:PDF.rgb(...(layout.logo_background_rgb||[1,1,1]))});
      page.drawImage(image,{
        x:(region[0]+region[2]-width)/2,
        y:size.height-(region[1]+region[3]+height)/2,
        width,height
      });
    }
    for(const [value,field] of [[school,"school_row_top_left"],[teacher,"teacher_row_top_left"]]){
      if(!value)continue; // no fabricated placeholder identity
      const box=layout[field];
      // Draw only over original underscores, within the ORIGINAL colored
      // identity panel. Preserve "NAMA SEKOLAH"/"NAMA GURU" on the left.
      const image=await doc.embedPng(await fillImage(value,box));
      page.drawRectangle({x:box[0],y:size.height-box[3],
        width:box[2]-box[0],height:box[3]-box[1],
        color:PDF.rgb(...layout.identity_background_rgb)});
      page.drawImage(image,{x:box[0],y:size.height-box[3],
        width:box[2]-box[0],height:box[3]-box[1]});
    }
    if(doc.getPageCount()!==before)throw Error("Bilangan halaman RPT telah berubah.");
    return {hasLogo:!!logoBytes,hasSchool:!!school,hasTeacher:!!teacher,
            pages:before,document:doc};
  }
  async function fetchProfile(){
    const response=await fetch(PROFILE,{
      credentials:"same-origin",cache:"no-store",redirect:"error"
    });
    if(response.status===401)throw Error("Sila log masuk semula untuk mendapatkan Profil Guru.");
    if(!response.ok)throw Error("Profil Guru belum dapat dibaca. Simpan Profil Guru dan cuba lagi.");
    const body=await response.json();
    if(!body||!body.profile||typeof body.profile!=="object")throw Error("Profil Guru belum tersedia.");
    return body.profile;
  }
  async function fetchLogo(){
    const response=await fetch(LOGO,{
      credentials:"same-origin",cache:"no-store",redirect:"error"
    });
    if(response.status===404)return null;
    if(!response.ok)throw Error("Logo sekolah tidak dapat dibaca. Semak Profil Guru.");
    const blob=await response.blob();
    if(blob.type!=="image/png"||blob.size<16||blob.size>460800)
      throw Error("Logo sekolah tersimpan tidak sah.");
    return new Uint8Array(await blob.arrayBuffer());
  }
  async function coverLayout(){
    const response=await fetch(LAYOUT,{
      credentials:"same-origin",cache:"no-store",redirect:"error"
    });
    if(!response.ok)throw Error("Ruang muka depan RPT belum dapat disahkan.");
    return response.json();
  }
  async function sourcePdf(code,year){
    if(!/^[a-z_]{2,36}$/.test(code)||!Number.isInteger(year)||year<2||year>6)
      throw Error("Pilihan RPT tidak sah.");
    const response=await fetch(ROOT+encodeURIComponent(code)+"/"+year+".pdf",{
      credentials:"same-origin",cache:"no-store",redirect:"error"
    });
    if(response.status===401)throw Error("Sila log masuk semula untuk muat turun RPT.");
    if(response.status===403)throw Error("Akses fail RPT tidak dibenarkan.");
    if(!response.ok)throw Error("Fail RPT belum tersedia (HTTP "+response.status+").");
    if(!response.headers.get("content-type")?.toLowerCase().startsWith("application/pdf"))
      throw Error("Pelayan tidak memulangkan PDF RPT.");
    const bytes=await response.arrayBuffer();
    if(bytes.byteLength<8000||bytes.byteLength>MAX_PDF||
       String.fromCharCode(...new Uint8Array(bytes.slice(0,5)))!=="%PDF-")
      throw Error("Fail PDF asal tidak sah.");
    const declaredSha=response.headers.get("X-RPT-Source-SHA256");
    if(!declaredSha||!/^[a-f0-9]{64}$/.test(declaredSha))
      throw Error("PDF belum disahkan untuk pengisian ruang asal.");
    if(!crypto.subtle)throw Error("Pelayar perlu sambungan HTTPS untuk semakan PDF.");
    const actualSha=Array.from(new Uint8Array(
      await crypto.subtle.digest("SHA-256",bytes)
    )).map(b=>b.toString(16).padStart(2,"0")).join("");
    const transformed=response.headers.get("X-RPT-Layout-Transform")==="dlp-flexible-time-v1";
    const outputSha=response.headers.get("X-RPT-Output-SHA256");
    if(transformed){
      if(!/^(mathematics|science)_dlp$/.test(code)||!outputSha||!/^[a-f0-9]{64}$/.test(outputSha)||actualSha!==outputSha)
        throw Error("Checksum PDF DLP tidak sepadan. Muat turun dibatalkan.");
    }else if(actualSha!==declaredSha)throw Error("Checksum PDF tidak sepadan. Muat turun dibatalkan.");
    return {bytes,sha:transformed?declaredSha:actualSha,paidCover:response.headers.get("X-RPT-Personalization-Allowed")==="1",
            coverUnverified:response.headers.get("X-RPT-Cover-Status")==="unverified",
            serverCover:response.headers.get("X-RPT-Personalization-Mode")==="server-unified-v1",
            serverApplied:response.headers.get("X-RPT-Personalization-Applied")==="1",
            serverSchool:response.headers.get("X-RPT-Has-School")==="1",
            serverTeacher:response.headers.get("X-RPT-Has-Teacher")==="1",
            serverLogo:response.headers.get("X-RPT-Has-Logo")==="1",
            ppkiUnits:response.headers.get("content-disposition")?.match(/UNIT_(1_2_3_4_5|2(?:_3(?:_4(?:_5)?)?)?)_2027\.pdf/)?.[1]||"2"};
  }
  async function downloadWithOriginalCover(code,year,openedViewer=null,mobileRequest=false){
    const source=await sourcePdf(code,year);
    // Entitlement is evaluated on the server for this PDF request.
    // Without an active paid entitlement, never fetch private profile or logo
    // and never invoke the PDF stamping library. Keep source bytes untouched.
    let output=source.bytes;
    let result={hasLogo:false,hasSchool:false,hasTeacher:false,
                personalized:false,coverUnverified:source.paidCover&&source.coverUnverified};
    if(source.serverCover){
      // The exact bytes have already been checked against the response hash.
      // Never fetch a profile or stamp a second cover on this path.
      result={hasLogo:source.serverLogo,hasSchool:source.serverSchool,hasTeacher:source.serverTeacher,
              personalized:source.paidCover&&source.serverApplied,coverUnverified:false,
              serverGenericPaid:source.paidCover&&!source.serverApplied};
    }else if(source.paidCover&&!source.coverUnverified){
      const PDF=window.PDFLib;
      if(!PDF||!PDF.PDFDocument)
        throw Error("Modul PDF tidak dapat dimuatkan. Refresh laman Web dan cuba semula.");
      const layout=validatedLayout(await coverLayout(),code+":"+year,source.sha);
      const profile=await fetchProfile();
      const logo=await fetchLogo();
      const original=await PDF.PDFDocument.load(source.bytes,{ignoreEncryption:false});
      result=await fillOriginalCover(original,profile,logo,layout,{PDFLib:PDF});
      result.personalized=true;
      output=await original.save({useObjectStreams:false});
    }
    const download=new Blob([output],{type:"application/pdf"});
    const url=URL.createObjectURL(download);
    const yearLabel=code.endsWith("_dlp")||code==="english"?"_YEAR_":"_TAHUN_";
    const ppki=code==="pengurusan_kehidupan_ppki";
    const ppkiEdition=source.ppkiUnits==="2"?"Unit 2":"Unit "+source.ppkiUnits[0]+"–"+source.ppkiUnits.at(-1);
    const filename=ppki?"CIKGULAJU_RPT_PPKI_PENGURUSAN_KEHIDUPAN_TAHUN_2_UNIT_"+
      source.ppkiUnits+"_2027.pdf":
      "CIKGULAJU_RPT_"+code.toUpperCase()+yearLabel+year+
      (result.personalized?"_2027_ISI_PROFIL.pdf":(result.coverUnverified||result.serverGenericPaid)?"_2027_ASAL.pdf":"_2027_PERCUMA.pdf");
    if(ppki)result.ppkiEdition=ppkiEdition;
    function downloadLink(doc){
      const link=doc.createElement("a");
      link.href=url;
      link.download=filename;
      link.textContent="Simpan PDF RPT";
      link.style.cssText="display:inline-block;background:#087568;color:white;padding:14px 20px;border-radius:12px;font:bold 17px system-ui;text-decoration:none;";
      return link;
    }
    // A single tap on the RPT screen downloads the final file directly.
    // No new tab and no second "Simpan PDF" button (including on mobile).
    const link=downloadLink(document);
    link.hidden=true;
    try{
      document.body.appendChild(link);link.click();link.remove();
    }finally{setTimeout(()=>URL.revokeObjectURL(url),60000);}
    result.delivery="direct-download";
    return result;
  }
  if(typeof window!=="undefined"){
    window.downloadCikguLajuRPT=async function(code,year,name,output,button,openedViewer=null,mobileRequest=false){
      if(!Number.isInteger(year)||year===1){
        if(output)output.textContent="Tahun 1 KP2027 belum dibuka untuk muat turun.";
        return false;
      }
      if(button)button.disabled=true;
      if(output)output.textContent=code==="pengurusan_kehidupan_ppki"?
        "Menyediakan agihan PdP PPKI…":
        "Menyediakan RPT 2027. Identiti sekolah hanya dicetak untuk akaun berbayar aktif…";
      try{
        const status=await downloadWithOriginalCover(code,year,openedViewer,mobileRequest);
        if(output)output.textContent="PDF RPT berjaya dimuat turun. "+
          (status.personalized
           ? "Muka depan asal diisi untuk akaun berbayar aktif, tiada halaman tambahan."+
             ((!status.hasLogo||!status.hasSchool||!status.hasTeacher)
               ? " Maklumat belum diisi: "+
                 [!status.hasLogo&&"logo sekolah",!status.hasSchool&&"nama sekolah",
                  !status.hasTeacher&&"nama guru"].filter(Boolean).join(", ")+
                 ". Lengkapkan dalam Profil Guru.":"")
           : status.serverGenericPaid
             ? "RPT asal dimuat turun. Lengkapkan Profil Guru untuk mencetak identiti sekolah."
             : status.coverUnverified
             ? "PDF asal dimuat turun tanpa cetakan identiti sekolah kerana muka depan versi ini belum disahkan. Akses berbayar anda kekal."
             : code==="pengurusan_kehidupan_ppki"
             ? "Agihan PdP bagi "+status.ppkiEdition+"."
             : "Versi percuma tanpa nama guru, nama sekolah atau logo. Maklumat Profil Guru tetap disimpan.");
        return true;
      }catch(error){
        if(openedViewer && !openedViewer.closed){
          try{openedViewer.close();}catch(_ignored){}
        }
        if(output)output.textContent=error?.message||"Muat turun RPT tidak berjaya.";
        return false;
      }finally{
        if(button)button.disabled=button.id==="rpt-download"
          ?(document.getElementById("rpt-subject")?.value!==code||
            Number(document.getElementById("rpt-year")?.value)!==year):false;
      }
    };
  }
  // CI can test the EXACT function used by the browser, with a synthetic
  // PNG text generator and no real user credentials.
  if(typeof module!=="undefined"&&module.exports){
    module.exports={fillOriginalCover,validatedLayout,profileText,fitText};
  }
})();
