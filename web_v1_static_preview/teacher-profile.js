"use strict";
/* Editable teacher profile and weekly timetable.
   The browser never sees service keys or chooses a Telegram user ID. */
const teacherProfileState = {
  loaded: false, profileVersion: "", timetableVersion: "",
  classNames: [], savedPeriods: 0, savedProfile: null, savedTimetable: null,
  classAliases: {},
};
const teacherDays = ["Isnin","Selasa","Rabu","Khamis","Jumaat","Sabtu","Ahad"];
// Full, source-compatible names so RPH Hari Ini can match a saved period.
// Previously the subject was a datalist text field: difficult to scroll and
// inconsistent between mobile browsers. Keep legacy/custom values losslessly.
const teacherSubjectGroups = [
  { label:"Subjek sekolah rendah", values:[
    {value:"Bahasa Arab",label:"Bahasa Arab"},
    {value:"Bahasa Melayu",label:"Bahasa Melayu"},
    {value:"English",label:"Bahasa Inggeris (SK)"},
    {value:"Matematik",label:"Matematik"},
    {value:"Pendidikan Islam",label:"Pendidikan Islam"},
    {value:"Pendidikan Jasmani",label:"Pendidikan Jasmani (PJ)"},
    {value:"Pendidikan Jasmani dan Pendidikan Kesihatan",label:"Pendidikan Jasmani dan Pendidikan Kesihatan (PJPK)"},
    {value:"Pendidikan Kesihatan",label:"Pendidikan Kesihatan (PK)"},
    {value:"Pendidikan Moral",label:"Pendidikan Moral"},
    {value:"Pendidikan Muzik",label:"Pendidikan Muzik"},
    {value:"Pendidikan Seni Visual",label:"Pendidikan Seni Visual (PSV)"},
    {value:"Reka Bentuk dan Teknologi",label:"Reka Bentuk dan Teknologi (RBT)"},
    {value:"Sains",label:"Sains"},
    {value:"Sejarah",label:"Sejarah"},
    ...(window.cikgulajuSubjectVariants || []).map(({label,code})=>({value:label,label,code})),
  ]},
  { label:"Waktu bukan PdP", values:["Kokurikulum","Perhimpunan","Rehat"].map(label=>({value:label,label})) },
];
const timetableSubjectCollator = new Intl.Collator("ms-MY",{sensitivity:"base"});
for(const group of teacherSubjectGroups){
  group.values.sort((a,b)=>timetableSubjectCollator.compare(a.label,b.label));
}
const subjectNames = new Set(teacherSubjectGroups.flatMap(group=>group.values.map(row=>row.value)));
const timetableOtherSubject = "__cikgulaju_custom_subject__";
const profileForm = document.getElementById("teacher-profile-form");
const teacherNameField = document.getElementById("profile-name");
function uppercaseTeacherName() {
  // Uppercase while typing, pasting and autofill without moving the caret.
  const original = teacherNameField.value;
  const uppercase = original.toLocaleUpperCase("ms-MY");
  if (original === uppercase) return;
  const start = teacherNameField.selectionStart;
  const end = teacherNameField.selectionEnd;
  teacherNameField.value = uppercase;
  if (start !== null && end !== null) {
    teacherNameField.setSelectionRange(
      original.slice(0,start).toLocaleUpperCase("ms-MY").length,
      original.slice(0,end).toLocaleUpperCase("ms-MY").length,
    );
  }
}
teacherNameField.addEventListener("input", uppercaseTeacherName);
teacherNameField.addEventListener("change", uppercaseTeacherName);
const timetableBody = document.getElementById("timetable-rows");
const profileSetupStatus = document.getElementById("profile-setup-status");
const profileSetupNext = document.getElementById("profile-setup-next");

function savedProfileReadiness() {
  if (!teacherProfileState.loaded || !teacherProfileState.savedProfile) return null;
  let saved;
  try { saved=JSON.parse(teacherProfileState.savedProfile); }
  catch (_err) { return null; }
  const checks=[
    {label:"Nama Guru",ready:Boolean(teacherProfileState.profileVersion &&
      saved.display_name && saved.display_name.trim()),target:teacherNameField},
    {label:"Sekolah",ready:Boolean((saved.manual_school && saved.school_name) ||
      (saved.school_code && saved.state_name && saved.district_name)),target:
      manualSchoolMode() ? schoolNameField :
      !schoolDirectoryOption.checked ? schoolDirectoryOption :
      !schoolStateField.value ? schoolStateField :
      !schoolDistrictField.value ? schoolDistrictField : schoolChoiceField},
    {label:"Kelas",ready:Array.isArray(saved.class_names) &&
      saved.class_names.length>0,target:document.getElementById("profile-classes")},
    {label:"Jadual Hari Ini",ready:teacherProfileState.savedPeriods>0,
      target:timetableAddButton},
  ];
  return checks;
}

function renderProfileReadiness() {
  const checks=savedProfileReadiness();
  if (!checks) {
    profileSetupStatus.textContent="Maklumat persediaan belum tersedia. Tekan Refresh Profil.";
    profileSetupNext.disabled=true;
    return;
  }
  const done=checks.filter(check=>check.ready).length;
  const next=checks.find(check=>!check.ready);
  profileSetupStatus.textContent="Persediaan "+done+"/4: "+
    checks.map(check=>(check.ready?"✓ ":"○ ")+check.label).join(" · ")+
    (next ? ". Langkah seterusnya: "+next.label+"." : ". Semua maklumat asas sudah tersedia.");
  profileSetupNext.disabled=!next;
  profileSetupNext.hidden=!next;
}

profileSetupNext.addEventListener("click",()=>{
  const next=savedProfileReadiness()?.find(check=>!check.ready);
  if (!next || !next.target || next.target.disabled) return;
  const target=schoolCombos.get(next.target)?.input||next.target;
  target.scrollIntoView({block:"center",behavior:"smooth"});
  target.focus({preventScroll:true});
});

const profileMessage = document.getElementById("profile-save-status");
const timetableMessage = document.getElementById("timetable-save-status");
const profileSaveButton = document.getElementById("profile-save");
const timetableSaveButton = document.getElementById("timetable-save");
const timetableAddButton = document.getElementById("timetable-add");
const timetableEditor = document.getElementById("timetable-editor");
const timetableDay = document.getElementById("timetable-day");
const timetableCopyDay = document.getElementById("timetable-copy-day");
const timetableCopyButton = document.getElementById("timetable-copy");
let timetableSaving = false;
const timetableReader = document.getElementById("timetable-reader");
const timetableReaderFile = document.getElementById("timetable-reader-file");
const timetableReaderStart = document.getElementById("timetable-reader-start");
const timetableReaderStatus = document.getElementById("timetable-reader-status");
const timetableReaderReview = document.getElementById("timetable-reader-review");
const timetableReaderTitle = document.getElementById("timetable-reader-review-title");
const timetableReaderNote = document.getElementById("timetable-reader-review-note");
const timetableReaderFields = document.getElementById("timetable-reader-fields");
const timetableReaderPreview = document.getElementById("timetable-reader-preview");
const timetableReaderReportRows = document.getElementById("timetable-reader-report-rows");
const timetableReaderUnclear = document.getElementById("timetable-reader-unclear");
const timetableReaderUnclearTitle = document.getElementById("timetable-reader-unclear-title");
const timetableReaderUnclearList = document.getElementById("timetable-reader-unclear-list");
const timetableReaderUnclearNote = document.getElementById("timetable-reader-unclear-note");
const timetableReaderNext = document.getElementById("timetable-reader-next");
const timetableReaderBack = document.getElementById("timetable-reader-back");
const timetableReaderDismiss = document.getElementById("timetable-reader-dismiss");
const timetableReaderFeedback = document.getElementById("timetable-reader-feedback");
let timetableReview = null;
let timetableReadRequest = null;
let timetableImportSaving = false;
const schoolLogoFile = document.getElementById("school-logo-file");
const schoolLogoUpload = document.getElementById("school-logo-upload");
const schoolLogoStatus = document.getElementById("school-logo-status");
const schoolLogoPreview = document.getElementById("school-logo-preview");
const schoolLogoPlaceholder = document.getElementById("school-logo-placeholder");
const schoolLogoAutoButton = document.getElementById("school-logo-auto");
const schoolLogoSelectionImage = document.getElementById("school-logo-selection-preview");
const schoolLogoSelectionStatus = document.getElementById("school-logo-selection-status");
let schoolLogoSelectionUrl = null;
let schoolLogoSelectionRequest = null;
let schoolLogoSelection = null;
let schoolLogoObjectUrl = null;
let schoolLogoPresent = null;
let schoolLogoLoadId = 0;
let profileSaving = false;
let schoolLogoSaving = false;
let pendingSchoolLogoCode = "";

function setTeacherIdentity(profile) {
  // Only use the name explicitly saved in the shared teacher profile.
  // Telegram widget usernames are not substitutes for the teacher's name.
  const name = typeof profile?.display_name === "string" && profile.display_name.trim()
    ? profile.display_name.trim().toLocaleUpperCase("ms-MY") : "CIKGU";
  const school = typeof profile?.school_name === "string" && profile.school_name.trim()
    ? profile.school_name.trim() : "Ruang Guru";
  document.getElementById("sidebar-teacher-name").textContent = name;
  document.getElementById("sidebar-school-name").textContent = school;
  document.getElementById("workspace-teacher-name").textContent = name;
}

function setSchoolLogoPreview(blob) {
  if (schoolLogoObjectUrl) URL.revokeObjectURL(schoolLogoObjectUrl);
  schoolLogoObjectUrl = URL.createObjectURL(blob);
  schoolLogoPreview.src = schoolLogoObjectUrl;
  schoolLogoPreview.hidden = false;
  schoolLogoPlaceholder.hidden = true;
}

function clearStoredSchoolLogo() {
  ++schoolLogoLoadId;
  if (schoolLogoObjectUrl) URL.revokeObjectURL(schoolLogoObjectUrl);
  schoolLogoObjectUrl = null;
  schoolLogoPreview.hidden = true;
  schoolLogoPreview.removeAttribute("src");
  schoolLogoPlaceholder.hidden = false;
  schoolLogoPresent = null;
}

async function loadSchoolLogo() {
  const loadId=++schoolLogoLoadId;
  try {
    const response = await fetch("/api/web/teacher/school-logo", {
      credentials:"same-origin",cache:"no-store",
    });
    if(loadId!==schoolLogoLoadId)return null;
    if (response.status === 404) {
      clearStoredSchoolLogo();
      schoolLogoPresent = false;
      schoolLogoStatus.textContent = "Belum ada logo sekolah. Pilih fail atau gunakan Ambil Logo Automatik.";
      return false;
    }
    if (!response.ok) throw new Error("Logo sekolah tidak dapat dimuatkan.");
    const blob = await response.blob();
    if(loadId!==schoolLogoLoadId)return null;
    if (blob.type !== "image/png" || blob.size > 460800) throw new Error("Logo tersimpan tidak sah.");
    setSchoolLogoPreview(blob);
    schoolLogoPresent = true;
    schoolLogoStatus.textContent = "Logo tersimpan. Cetakan RPT berlogo memerlukan akses berbayar aktif.";
    return true;
  } catch (error) {
    if(loadId!==schoolLogoLoadId)return null;
    schoolLogoPresent = null; // unknown: never overwrite on a failed storage lookup
    schoolLogoStatus.textContent = error.message;
    return null;
  }
}

function validSchoolLogoFile(file) {
  return Boolean(file && file.size <= 2 * 1024 * 1024 &&
    ["image/png","image/jpeg","image/webp"].includes(file.type));
}

schoolLogoFile.addEventListener("change", () => {
  const file = schoolLogoFile.files?.[0];
  updateAutoLogoButton();
  if (!file) {
    void previewSelectedSchoolLogo();
    return;
  }
  clearSchoolLogoSelection();
  if (!validSchoolLogoFile(file)) {
    schoolLogoStatus.textContent = "Pilih imej PNG, JPG atau WebP maksimum 2 MB.";
    return;
  }
  ++schoolLogoLoadId;
  setSchoolLogoPreview(file);
  schoolLogoStatus.textContent = selectedLogoSchoolCode() && !savedLogoSchoolCode()
    ? "Tekan Simpan Maklumat Guru untuk menyimpan sekolah dan logo ini."
    : "Tekan Muat Naik Logo untuk menyimpan.";
});

const schoolLogoCatalogSize=512;

async function schoolLogoToPng(file, {catalog=false}={}) {
  // Canvas removes image metadata and normalizes PNG/JPEG/WebP to a compact,
  // static PNG. Private server accepts PNG only, independently validating it.
  const url=URL.createObjectURL(file),picture=new Image();
  try {
    picture.src=url;
    await picture.decode();
    if (picture.width < 32 || picture.height < 32 ||
        picture.width * picture.height > 12000000)
      throw new Error("Dimensi gambar tidak sah atau terlalu besar.");
    for (const side of [512,420,320,240]) {
      const fit=side/Math.max(picture.width,picture.height);
      const factor=catalog ? fit : Math.min(1,fit);
      const width=Math.max(catalog ? 1 : 32,Math.round(picture.width*factor));
      const height=Math.max(catalog ? 1 : 32,Math.round(picture.height*factor));
      const canvas=document.createElement("canvas");
      canvas.width=catalog ? schoolLogoCatalogSize : width;
      canvas.height=catalog ? schoolLogoCatalogSize : height;
      const ctx=canvas.getContext("2d");
      if (!ctx) throw new Error("Pemprosesan logo tidak tersedia.");
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.imageSmoothingQuality="high";
      ctx.drawImage(picture,Math.round((canvas.width-width)/2),
        Math.round((canvas.height-height)/2),width,height);
      const png=await new Promise(resolve=>canvas.toBlob(resolve,"image/png"));
      if (png?.type==="image/png" && png.size>0 && png.size<450*1024)
        return png;
    }
    throw new Error("Fail terlalu rumit untuk dijadikan logo. Cuba gambar lebih kecil.");
  } finally {
    URL.revokeObjectURL(url);
  }
}

// Uploads send the saved school code to guard against stale browser tabs.
function savedLogoSchoolCode() {
  if (manualSchoolMode() || !teacherProfileState.loaded || !teacherProfileState.savedProfile) return "";
  let saved;
  try {saved=JSON.parse(teacherProfileState.savedProfile);}catch(_err){return "";}
  const current=document.getElementById("profile-school-choice").value;
  return saved?.school_code && saved.school_code===current ? current : "";
}
function selectedLogoSchoolCode() {
  const code=schoolChoiceField.value;
  return !manualSchoolMode() && teacherProfileState.loaded && schoolCatalogOptions.some(row=>row.value===code) ? code : "";
}

function savedManualLogoVersion() {
  if(!manualSchoolMode()||!teacherProfileState.loaded)return "";
  const saved=JSON.parse(teacherProfileState.savedProfile||"{}");
  const editor=profileEditorData();
  return saved.manual_school && saved.school_name &&
    saved.school_name===editor.school_name && saved.state_name===editor.state_name
    ? teacherProfileState.profileVersion : "";
}
function updateAutoLogoButton() {
  const saved=savedLogoSchoolCode();
  const preview=selectedLogoSchoolCode()&&!saved;
  const changingSchool=teacherProfileState.loaded &&
    schoolChoiceField.value!==(JSON.parse(teacherProfileState.savedProfile || "{}").school_code || "");
  schoolLogoAutoButton.textContent=preview?"Lihat Logo Sekolah":"Ambil Logo Automatik";
  const busy=profileSaving || schoolLogoSaving;
  for(const option of [schoolManualOption,schoolDirectoryOption])
    option.disabled=busy || !teacherProfileState.loaded;
  schoolLogoAutoButton.disabled=busy || !(saved || (preview && !schoolLogoFile.files?.length));
  schoolLogoUpload.disabled=busy || (manualSchoolMode() ? !savedManualLogoVersion() : changingSchool) ||
    !validSchoolLogoFile(schoolLogoFile.files?.[0]);
  schoolLogoFile.disabled=busy;
  profileSaveButton.disabled=busy || !teacherProfileState.loaded;
}

function clearSchoolLogoSelection() {
  schoolLogoSelectionRequest?.abort();
  schoolLogoSelectionRequest=null;
  schoolLogoSelection=null;
  if(schoolLogoSelectionUrl)URL.revokeObjectURL(schoolLogoSelectionUrl);
  schoolLogoSelectionUrl=null;
  schoolLogoSelectionImage.hidden=true;
  schoolLogoSelectionImage.removeAttribute("src");
  schoolLogoSelectionImage.parentElement.classList.remove("is-candidate");
  schoolLogoSelectionStatus.hidden=true;
  schoolLogoSelectionStatus.textContent="";
}

async function fetchSchoolLogoCandidate(path, signal) {
  const response=await fetch(path,{
    credentials:"same-origin",cache:"no-store",redirect:"error",signal,
  });
  if(response.status===404)return null;
  if(!response.ok)throw new Error("Sumber logo sekolah belum dapat dihubungi.");
  const blob=await response.blob();
  if(!["image/png","image/jpeg","image/gif"].includes(blob.type) ||
      blob.size<=0 || blob.size>2*1024*1024)
    throw new Error("Logo daripada sumber tidak sah. Sila muat naik sendiri.");
  return {blob, saved:response.headers.get("X-School-Logo-Saved")==="1"};
}

function previewSelectedSchoolLogo() {
  clearSchoolLogoSelection();
  const code=selectedLogoSchoolCode();
  if(!code || savedLogoSchoolCode() || schoolLogoFile.files?.length)return;
  const request=new AbortController();
  schoolLogoSelectionRequest=request;
  schoolLogoSelectionImage.parentElement.classList.add("is-candidate");
  schoolLogoSelectionStatus.hidden=false;
  schoolLogoSelectionStatus.textContent="Memuatkan logo sekolah yang dipilih…";
  const ready=(async()=>{
    const query=new URLSearchParams({school_code:code});
    const candidate=await fetchSchoolLogoCandidate("/api/web/teacher/school-logo-preview?"+query,request.signal);
    if(!candidate)return null;
    const png=candidate.saved ? candidate.blob : await schoolLogoToPng(candidate.blob,{catalog:true});
    return {...candidate,png};
  })();
  schoolLogoSelection={code,ready,signal:request.signal};
  void (async()=>{
    try {
      const candidate=await ready;
      if(request.signal.aborted || selectedLogoSchoolCode()!==code || savedLogoSchoolCode())return;
      if(!candidate){
        schoolLogoSelectionStatus.textContent="Logo automatik belum tersedia untuk sekolah ini. Boleh pilih fail sendiri.";
        return;
      }
      schoolLogoSelectionUrl=URL.createObjectURL(candidate.png);
      schoolLogoSelectionImage.src=schoolLogoSelectionUrl;
      await schoolLogoSelectionImage.decode();
      if(request.signal.aborted || selectedLogoSchoolCode()!==code || savedLogoSchoolCode())return;
      schoolLogoSelectionImage.hidden=false;
      schoolLogoSelectionStatus.textContent="Tekan Simpan Maklumat Guru untuk menyimpan sekolah dan logo ini.";
    }catch(error){
      if(!request.signal.aborted)schoolLogoSelectionStatus.textContent=error.message;
    }
  })();
}
async function saveCandidateLogoToPrivateStorage(png, code, automatic=false, manualVersion="") {
  const body=new FormData();
  body.append("logo",png,"logo.png");
  body.append("school_code",code);
  if(automatic)body.append("automatic","1");
  if(manualVersion)body.append("manual_profile_version",manualVersion);
  const response=await fetch("/api/web/teacher/school-logo",{
    method:"POST",credentials:"same-origin",cache:"no-store",body,
  });
  const result=await response.json().catch(()=>({}));
  if(!response.ok || result.saved!==true)
    throw new Error(result.error||"Logo tidak berjaya disimpan.");
}
async function importSavedSchoolLogo(automatic=false) {
  const code=savedLogoSchoolCode();
  if(!code || schoolLogoAutoButton.disabled)return;
  if(automatic && (schoolLogoPresent!==false || schoolLogoFile.files?.length))return;
  if(!automatic && schoolLogoPresent===true &&
     !window.confirm("Logo sekolah sedia ada akan diganti. Teruskan?"))return;
  schoolLogoSaving=true;
  updateAutoLogoButton();
  schoolLogoStatus.textContent="Mengambil logo sekolah berdasarkan kod sekolah…";
  try {
    const candidate=await fetchSchoolLogoCandidate("/api/web/teacher/school-logo-candidate");
    if(!candidate)throw new Error("Logo automatik belum tersedia. Boleh muat naik logo sendiri.");
    // The browser normalizes metadata, transparency and GIF first frame before
    // the same server-side PNG validation used for manual private uploads.
    const png=await schoolLogoToPng(candidate.blob,{catalog:true});
    if(savedLogoSchoolCode()!==code)throw new Error(
      "Sekolah berubah semasa logo dimuatkan. Simpan profil dan cuba lagi.");
    await saveCandidateLogoToPrivateStorage(png,code,automatic);
    await loadSchoolLogo();
    schoolLogoStatus.textContent=
      "Logo sekolah berjaya diambil dan disimpan. Sila semak lencana sebelum mencetak RPT.";
  }catch(error){
    schoolLogoStatus.textContent=error.message;
  }finally{
    schoolLogoSaving=false;
    updateAutoLogoButton();
  }
}
async function loadProfileSchoolLogo() {
  if(await loadSchoolLogo()===false)await importSavedSchoolLogo(true);
}
schoolLogoAutoButton.addEventListener("click",()=>{
  if(savedLogoSchoolCode())void importSavedSchoolLogo();
  else void previewSelectedSchoolLogo();
});

schoolLogoUpload.addEventListener("click", async () => {
  const file = schoolLogoFile.files?.[0];
  if (!file || schoolLogoUpload.disabled || !teacherProfileState.loaded) return;
  const code=savedLogoSchoolCode();
  const manualVersion=savedManualLogoVersion();
  schoolLogoSaving=true;
  updateAutoLogoButton();
  schoolLogoStatus.textContent = "Memproses dan menyimpan logo sekolah…";
  try {
    const png=await schoolLogoToPng(file);
    await saveCandidateLogoToPrivateStorage(png,code,false,manualVersion);
    schoolLogoFile.value = "";
    updateAutoLogoButton();
    await loadSchoolLogo();
    schoolLogoStatus.textContent = "Logo sekolah berjaya disimpan. Ia dicetak pada RPT hanya jika akses berbayar aktif.";
  } catch (error) {
    schoolLogoStatus.textContent = error.message;
  }finally{
    schoolLogoSaving=false;
    updateAutoLogoButton();
  }
});

function profileEditorData() {
  return {
    display_name: teacherNameField.value.trim().toLocaleUpperCase("ms-MY"),
    school_name: manualSchoolMode() ? schoolNameField.value.trim().toLocaleUpperCase("ms-MY") : schoolNameField.value.trim(),
    state_name: manualSchoolMode() ? (JSON.parse(teacherProfileState.savedProfile||"{}").state_name||schoolStateField.value) : schoolStateField.value,
    district_name: manualSchoolMode() ? "" : schoolDistrictField.value,
    school_code: manualSchoolMode() ? "" : schoolChoiceField.value,
    class_names: teacherClassLines(),
    ...(manualSchoolMode() ? {manual_school:true} : {}),
  };
}
function hasUnsavedTeacherChanges() {
  if (!teacherProfileState.loaded) return false;
  return timetableReview!==null ||
         JSON.stringify(profileEditorData()) !== teacherProfileState.savedProfile ||
         JSON.stringify(timetableValueRows()) !== teacherProfileState.savedTimetable;
}
async function refreshTeacherProfile() {
  if (hasUnsavedTeacherChanges() &&
      !window.confirm("Ada maklumat belum disimpan. Teruskan Refresh?")) return;
  await loadTeacherProfile();
}
document.getElementById("profile-refresh").addEventListener("click", refreshTeacherProfile);
document.querySelector('[data-web-view="account"]').addEventListener("click", () => {
  if (!hasUnsavedTeacherChanges()) loadTeacherProfile();
});
document.querySelector('[data-web-view="rph"]').addEventListener("click", () => {
  if (typeof loadTeacherClasses === "function") loadTeacherClasses();
});

function teacherClassLines() {
  return document.getElementById("profile-classes").value.split(/\r?\n/)
    .map(s => s.trim()).filter(Boolean);
}

function makeTimetableSelect(values, selected, field, placeholder) {
  const select = document.createElement("select");
  select.dataset.field = field;
  if (placeholder) select.add(new Option(placeholder, ""));
  for (const text of values) select.add(new Option(text, text));
  const existing = selected && values.find(value=>value.toLowerCase()===selected.toLowerCase());
  if (selected && !existing) {
    select.add(new Option(selected + " (semak profil)", selected));
  }
  select.value = existing || selected || (placeholder ? "" : values[0] || "");
  select.setAttribute("aria-label", field);
  return select;
}

function makeTimetableSubjectPicker(value, index) {
  const wrap=document.createElement("div");
  wrap.className="timetable-subject-picker";
  const choose=document.createElement("select");
  choose.dataset.field="subject";
  choose.setAttribute("aria-label","Pilih subjek untuk waktu "+(index+1));
  const search=document.createElement("input");
  search.type="search";
  search.placeholder="Taip untuk cari subjek";
  search.autocomplete="off";
  search.setAttribute("aria-label","Cari subjek untuk waktu "+(index+1));

  function renderOptions(selected){
    const words=selectSearchText(search.value).split(" ").filter(Boolean);
    const options=[];
    for(const group of teacherSubjectGroups){
      const matches=group.values.filter(({value,label,code})=>
        value===selected || words.every(word=>selectSearchText(label+" "+value+" "+(code||"")).includes(word)));
      if(!matches.length)continue;
      const groupOptions=document.createElement("optgroup");
      groupOptions.label=group.label;
      groupOptions.append(...matches.map(({value,label})=>new Option(label,value)));
      options.push(groupOptions);
    }
    choose.replaceChildren(new Option(options.length?"Pilih subjek":"Tiada subjek sepadan",""),
      ...options,new Option("Lain-lain — taip sendiri",timetableOtherSubject));
    choose.value=selected;
  }
  const custom=document.createElement("input");
  custom.type="text";
  custom.dataset.field="subject_custom";
  custom.maxLength=60;
  custom.placeholder="Taip nama subjek";
  custom.setAttribute("aria-label","Nama subjek lain untuk waktu "+(index+1));
  const saved=typeof value==="string"?value:"";
  const isKnown=subjectNames.has(saved);
  renderOptions(isKnown?saved:(saved?timetableOtherSubject:""));
  custom.value=isKnown?"":saved;
  custom.hidden=choose.value!==timetableOtherSubject;
  custom.disabled=custom.hidden;
  choose.addEventListener("change",()=>{
    const isCustom=choose.value===timetableOtherSubject;
    search.value="";
    renderOptions(choose.value);
    custom.hidden=!isCustom;
    custom.disabled=!isCustom;
    timetableMessage.textContent="Perubahan jadual belum disimpan.";
    if(isCustom)custom.focus();
  });
  search.addEventListener("input",()=>renderOptions(choose.value));
  search.addEventListener("keydown",event=>{
    if(event.key==="Enter"){
      event.preventDefault();
      choose.focus();
    }
  });
  wrap.append(search,choose,custom);
  return wrap;
}

function makeTimetableInput(type, field, value) {
  const input = document.createElement("input");
  input.type = type;
  input.dataset.field = field;
  input.value = value || "";
  input.setAttribute("aria-label", field);
  if (type === "text") {
    input.maxLength = 60;
    input.placeholder = "Taip nama subjek";
  }
  return input;
}

function timetableValueRows() {
  return [...timetableBody.querySelectorAll("tr")].map(tr => {
    const entry = {};
    for (const field of ["day","start","end","class_name","subject"]) {
      const control=tr.querySelector('[data-field="' + field + '"]');
      entry[field]=field==="subject" && control.value===timetableOtherSubject
        ? tr.querySelector('[data-field="subject_custom"]').value.trim()
        : control.value.trim();
    }
    return entry;
  });
}

function renderTeacherTimetable(entries) {
  timetableBody.replaceChildren();
  for (const [index, row] of entries.entries()) {
    const tr = document.createElement("tr");
    const fields = [
      makeTimetableSelect(teacherDays,row.day,"day",null),
      makeTimetableInput("time","start",row.start),
      makeTimetableInput("time","end",row.end),
      makeTimetableSelect(teacherProfileState.classNames,row.class_name,"class_name","Pilih kelas"),
      makeTimetableSubjectPicker(row.subject,index),
    ];
    for (const [fieldIndex,el] of fields.entries()) {
      const td=document.createElement("td");
      td.dataset.label=["Hari","Mula","Tamat","Kelas","Subjek"][fieldIndex];
      td.append(el);tr.append(td);
    }
    const action = document.createElement("button");
    action.type = "button";action.className = "remove-period";
    action.textContent = "Buang";action.setAttribute("aria-label","Buang waktu "+(index + 1));
    action.addEventListener("click", () => {
      const rows=timetableValueRows();
      rows.splice(index,1);
      renderTeacherTimetable(rows);
      timetableMessage.textContent="Perubahan jadual belum disimpan.";
    });
    const last=document.createElement("td");
    last.dataset.label="Buang";
    last.append(action);tr.append(last);
    timetableBody.append(tr);
  }
  updateTimetableDay();
}

function updateTimetableDay() {
  const day=timetableDay.value;
  const rows=timetableValueRows();
  const visible=day ? rows.filter(row=>row.day===day) : rows;
  [...timetableBody.rows].forEach((row,index)=>{
    row.hidden=Boolean(day && rows[index].day!==day);
  });
  const empty=document.getElementById("timetable-empty");
  empty.hidden=visible.length>0;
  empty.textContent=day
    ? "Tiada waktu untuk "+day+". Tambah waktu atau salin dari hari lain."
    : "Tiada waktu. Pilih hari untuk mula menambah waktu.";
  timetableAddButton.disabled=!teacherProfileState.loaded || !day;
  const previous=timetableCopyDay.value;
  timetableCopyDay.replaceChildren(new Option("Pilih hari asal",""));
  for(const source of teacherDays){
    if(source!==day && rows.some(row=>row.day===source))
      timetableCopyDay.add(new Option(source,source));
  }
  timetableCopyDay.value=[...timetableCopyDay.options].some(option=>option.value===previous) ? previous : "";
  timetableCopyDay.disabled=!teacherProfileState.loaded || !day || timetableCopyDay.options.length<2;
  timetableCopyButton.disabled=timetableCopyDay.disabled || !timetableCopyDay.value;
}

function setTeacherProfileButtons(enabled) {
  profileSaveButton.disabled=!enabled;
  timetableSaveButton.disabled=!enabled;
  timetableDay.disabled=!enabled;
  updateTimetableDay();
  timetableReaderFile.disabled=!enabled;
  updateTimetableReaderButtons();
  updateAutoLogoButton();
}

async function teacherApi(url, method, body) {
  const opts={method,credentials:"same-origin",cache:"no-store",
              headers:{"Accept":"application/json"}};
  if (body !== undefined) {
    opts.headers["Content-Type"]="application/json";
    opts.body=JSON.stringify(body);
  }
  const response=await fetch(url,opts);
  const data=await response.json().catch(()=>({}));
  if(!response.ok)throw new Error(
    (typeof data.error==="string" && data.error) ||
    (response.status===401 ? "Sesi tamat. Sila log masuk semula." : "Sambungan tidak tersedia (HTTP "+response.status+")."));
  return data;
}

// All choices come from the server's authenticated pangkalan data school directory.
// Keep existing free-text school profiles readable until their owner selects
// an exact school code; never silently replace or erase an old school name.
const schoolStateField=document.getElementById("profile-state");
const schoolDistrictField=document.getElementById("profile-district");
const schoolChoiceField=document.getElementById("profile-school-choice");
const schoolNameField=document.getElementById("profile-school");
const schoolPickerNotice=document.getElementById("profile-school-notice");
const schoolManualOption=document.getElementById("profile-school-manual");
const schoolDirectoryOption=document.getElementById("profile-school-directory");
const schoolFullNameLabel=document.querySelector('label[for="profile-school"]');
function manualSchoolMode(){return schoolManualOption.checked;}
function setSchoolMode(mode){
  const manual=mode==="manual",directory=mode==="directory";
  schoolManualOption.checked=manual;
  schoolDirectoryOption.checked=directory;
  for(const field of [schoolStateField,schoolDistrictField,schoolChoiceField])
    field.closest(".school-picker").hidden=!directory;
  document.getElementById("profile-school-name-wrap").hidden=!mode;
  document.querySelector(".school-logo-card").hidden=!mode;
  schoolPickerNotice.hidden=!mode;
  schoolLogoAutoButton.hidden=!directory;
  schoolNameField.readOnly=!manual;
  schoolNameField.placeholder=manual?"Contoh: Sekolah Swasta Seri Ilmu":"Dipaparkan selepas memilih sekolah";
  schoolFullNameLabel.textContent=manual?"Nama sekolah":"Nama penuh sekolah (direktori)";
  schoolNameField.required=manual;
}
const manualSchoolNotice="Taip nama sekolah sendiri. Kod sekolah, negeri dan PPD tidak diperlukan. Pilih fail logo sendiri jika mahu dan simpan bersama profil.";

let schoolPickerRequest=0;
let schoolCatalogOptions=[];

const schoolSelectData=new Map();

function schoolOptionLabel(control,row) {
  return control===schoolChoiceField ? row.label+" ("+row.value+")" : row.label;
}

const schoolCombos=new Map([
  [schoolStateField,initSearchableSelect(schoolStateField,"Taip nama negeri")],
  [schoolDistrictField,initSearchableSelect(schoolDistrictField,"Taip nama PPD")],
  [schoolChoiceField,initSearchableSelect(schoolChoiceField,"Taip nama atau kod sekolah",row=>schoolOptionLabel(schoolChoiceField,row))],
]);

function populateSchoolSelect(control, placeholder, items, saved="") {
  schoolSelectData.set(control,{items});
  control.replaceChildren(new Option(placeholder,""));
  for(const row of items)control.add(new Option(schoolOptionLabel(control,row),row.value));
  if(saved&&!items.some(row=>row.value===saved))
    control.add(new Option(saved.toLocaleUpperCase("ms-MY")+" (rekod lama — semak semula)",saved));
  control.value=saved;
  control.disabled=!items.length&&!saved;
  schoolCombos.get(control).update(items);
}

async function getSchoolChoices(kind, state="", district="") {
  const params=new URLSearchParams({kind});
  if(kind!=="states")params.set("state",state);
  if(kind==="schools")params.set("district",district);
  const data=await teacherApi("/api/web/teacher/school-directory?"+params,"GET");
  if(!Array.isArray(data.items))throw new Error("Senarai sekolah pangkalan data tidak sah.");
  return data.items;
}

async function populateSchoolDistricts(saved="", requestId=schoolPickerRequest) {
  const state=schoolStateField.value;
  populateSchoolSelect(schoolDistrictField,"Memuatkan PPD…",[]);
  populateSchoolSelect(schoolChoiceField,"Pilih PPD dahulu",[]);
  schoolCatalogOptions=[];
  if(!state) {
    populateSchoolSelect(schoolDistrictField,"Pilih negeri dahulu",[]);
    return;
  }
  const items=await getSchoolChoices("districts",state);
  if(requestId!==schoolPickerRequest||schoolStateField.value!==state)return;
  populateSchoolSelect(schoolDistrictField,"Pilih PPD / daerah pendidikan",items,saved);
}

async function populateSchoolNames(saved="",requestId=schoolPickerRequest) {
  const state=schoolStateField.value,district=schoolDistrictField.value;
  populateSchoolSelect(schoolChoiceField,"Memuatkan sekolah…",[]);
  schoolCatalogOptions=[];
  if(!state||!district) {
    populateSchoolSelect(schoolChoiceField,"Pilih PPD dahulu",[]);
    return;
  }
  const items=await getSchoolChoices("schools",state,district);
  if(requestId!==schoolPickerRequest||
     schoolStateField.value!==state||schoolDistrictField.value!==district)return;
  schoolCatalogOptions=items;
  populateSchoolSelect(schoolChoiceField,"Pilih sekolah",items,saved);
}

async function loadSchoolPickerForProfile(profile) {
  const seq=++schoolPickerRequest;
  const savedState=profile.state_name||"";
  const savedDistrict=profile.district_name||"";
  const savedCode=profile.school_code||"";
  const manual=!savedCode&&Boolean(profile.school_name?.trim());
  setSchoolMode(manual ? "manual" : (savedCode || savedState ? "directory" : ""));
  schoolNameField.value=(profile.school_name||"").toLocaleUpperCase("ms-MY");
  const currentStates=schoolSelectData.get(schoolStateField)?.items||
    [...schoolStateField.options].filter(option=>option.value).map(option=>({
      value:option.value,label:option.textContent.toLocaleUpperCase("ms-MY"),
    }));
  populateSchoolSelect(schoolStateField,"Pilih negeri",currentStates,savedState);
  populateSchoolSelect(schoolDistrictField,"Pilih negeri dahulu",[]);
  populateSchoolSelect(schoolChoiceField,"Pilih PPD dahulu",[]);
  schoolPickerNotice.textContent="Memuatkan negeri, PPD dan sekolah dari pangkalan data…";
  try {
    const states=await getSchoolChoices("states");
    if(seq!==schoolPickerRequest)return;
    populateSchoolSelect(schoolStateField,"Pilih negeri",states,savedState);
    if(!manual && savedState && savedDistrict) {
      await populateSchoolDistricts(savedDistrict,seq);
      await populateSchoolNames(savedCode,seq);
    } else if(!manual && savedState) {
      await populateSchoolDistricts("",seq);
    }
    if(seq!==schoolPickerRequest)return;
    // Use the server's verified full uppercase display label for a linked
    // school; old free-text profiles still keep their existing identity.
    const matchingSchool=savedCode && schoolCatalogOptions.find(row=>row.value===savedCode);
    if(matchingSchool)schoolNameField.value=matchingSchool.label;
    schoolPickerNotice.textContent=manual ? manualSchoolNotice : savedCode
      ? "Sekolah dipadankan melalui kod rasmi. Rujukan direktori Jun 2022."
      : savedState && profile.school_name
      ? "Nama sekolah lama dikekalkan. Pilih PPD dan sekolah untuk melengkapkan padanan rasmi."
      : "Pilih Negeri → PPD → Sekolah. Nama penuh akan diisi automatik (rujukan Jun 2022).";
  } catch(err) {
    if(seq!==schoolPickerRequest)return;
    // Account and timetable still work; do not wipe school data during outages.
    populateSchoolSelect(schoolStateField,"Pilih negeri",schoolSelectData.get(schoolStateField).items,savedState);
    if(savedDistrict&&!schoolDistrictField.value)
      populateSchoolSelect(schoolDistrictField,"Pilih PPD / daerah pendidikan",[],savedDistrict);
    if(savedCode&&!schoolChoiceField.value)
      populateSchoolSelect(schoolChoiceField,"Pilih sekolah",[],savedCode);
    schoolNameField.value=(profile.school_name||"").toLocaleUpperCase("ms-MY");
    schoolPickerNotice.textContent=manual ? manualSchoolNotice : "Direktori sekolah tidak tersedia. Maklumat lama dikekalkan; cuba Refresh Profil atau taip nama sekolah sendiri.";
  }
}

for(const control of schoolCombos.keys()) {
  const rows=[...control.options].filter(option=>option.value).map(option=>({
    value:option.value,label:option.textContent.toLocaleUpperCase("ms-MY"),
  }));
  populateSchoolSelect(control,control.options[0]?.textContent||"",rows,control.value);
}

for(const control of [schoolManualOption,schoolDirectoryOption])control.addEventListener("change",async()=>{
  if(!control.checked || !teacherProfileState.loaded || profileSaving || schoolLogoSaving)return;
  const manual=manualSchoolMode();
  const seq=++schoolPickerRequest;
  setSchoolMode(manual ? "manual" : "directory");
  clearSchoolLogoSelection();
  schoolLogoFile.value="";
  if(manual){
    schoolNameField.value="";
    schoolPickerNotice.textContent=manualSchoolNotice;
    schoolNameField.focus();
  }else{
    schoolNameField.value=schoolCatalogOptions.find(row=>row.value===schoolChoiceField.value)?.label||"";
    schoolPickerNotice.textContent="Pilih Negeri → PPD → Sekolah.";
    if(schoolStateField.value&&!schoolDistrictField.value){
      try{await populateSchoolDistricts("",seq);}
      catch(_err){if(seq===schoolPickerRequest)schoolPickerNotice.textContent="Direktori belum tersedia; cikgu boleh taip nama sekolah sendiri.";}
    }
  }
  updateAutoLogoButton();
});
schoolNameField.addEventListener("input",()=>{if(manualSchoolMode())updateAutoLogoButton();});
schoolStateField.addEventListener("change",async()=>{
  const seq=++schoolPickerRequest;
  if(manualSchoolMode()){
    populateSchoolSelect(schoolDistrictField,"Pilih PPD dahulu",[]);
    populateSchoolSelect(schoolChoiceField,"Pilih sekolah",[]);
    schoolCatalogOptions=[];
    schoolPickerNotice.textContent=manualSchoolNotice;
    updateAutoLogoButton();
    return;
  }
  clearSchoolLogoSelection();
  schoolLogoFile.value="";
  schoolNameField.value="";
  schoolPickerNotice.textContent="Memuatkan PPD negeri yang dipilih…";
  try {
    const districts=populateSchoolDistricts("",seq);
    updateAutoLogoButton();
    await districts;
    if(seq===schoolPickerRequest)
      schoolPickerNotice.textContent="Pilih PPD, kemudian sekolah.";
  } catch(err) {
    if(seq===schoolPickerRequest)
      schoolPickerNotice.textContent="PPD tidak dapat dimuatkan. Maklumat belum disimpan.";
  }
});
schoolDistrictField.addEventListener("change",async()=>{
  const seq=++schoolPickerRequest;
  clearSchoolLogoSelection();
  schoolLogoFile.value="";
  schoolNameField.value="";
  schoolPickerNotice.textContent="Memuatkan sekolah PPD yang dipilih…";
  try {
    const schools=populateSchoolNames("",seq);
    updateAutoLogoButton();
    await schools;
    if(seq===schoolPickerRequest)
      schoolPickerNotice.textContent="Pilih sekolah untuk mengisi nama penuh.";
  } catch(err) {
    if(seq===schoolPickerRequest)
      schoolPickerNotice.textContent="Senarai sekolah tidak dapat dimuatkan. Maklumat belum disimpan.";
  }
});
schoolChoiceField.addEventListener("change",()=>{
  const chosen=schoolCatalogOptions.find(row=>row.value===schoolChoiceField.value);
  schoolLogoFile.value="";
  updateAutoLogoButton();
  schoolNameField.value=chosen?.label||"";
  schoolPickerNotice.textContent=chosen
    ? "Nama rasmi sekolah diisi automatik; tekan Simpan Profil untuk menyimpannya di pangkalan data."
    : "Pilih sekolah daripada senarai.";
  void previewSelectedSchoolLogo();
});

async function loadTeacherProfile() {
  if(timetableSaving || timetableImportSaving || profileSaving || schoolLogoSaving)return;
  clearSchoolLogoSelection();
  clearStoredSchoolLogo();
  teacherProfileState.loaded=false;
  timetableReadRequest?.abort();
  timetableReader.hidden=true;
  timetableReaderFile.value="";
  timetableReview=null;
  timetableReaderStatus.textContent="";
  setTeacherProfileButtons(false);
  profileMessage.textContent="Memuatkan maklumat guru…";
  timetableMessage.textContent="Memuatkan jadual mengajar…";
  try {
    const result=await teacherApi("/api/web/teacher/profile","GET");
    if(!result.profile || !result.timetable || !Array.isArray(result.profile.class_names)
       || !Array.isArray(result.timetable.entries))throw new Error("Data profil tidak sah.");
    const profile=result.profile, timetable=result.timetable;
    teacherProfileState.classAliases=profile.timetable_class_aliases||{};
    teacherNameField.value=(profile.display_name || "Cikgu").toLocaleUpperCase("ms-MY");
    await loadSchoolPickerForProfile(profile);
    document.getElementById("profile-classes").value=profile.class_names.join("\n");
    setTeacherIdentity({...profile,school_name:schoolNameField.value});
    teacherProfileState.classNames=[...profile.class_names];
    teacherProfileState.profileVersion=profile.version || "";
    teacherProfileState.timetableVersion=timetable.version || "";
    teacherProfileState.savedPeriods=timetable.entries.length;
    teacherProfileState.savedProfile=JSON.stringify(profileEditorData());
    renderTeacherTimetable(timetable.entries);
    teacherProfileState.savedTimetable=JSON.stringify(timetableValueRows());
    teacherProfileState.loaded=true;
    timetableReader.hidden=result.timetable_auto_read!==true;
    setTeacherProfileButtons(true);
    renderProfileReadiness();
    void loadProfileSchoolLogo();
    profileMessage.textContent="Maklumat guru tersedia untuk disunting.";
    timetableMessage.textContent=timetable.entries.length+" waktu dimuatkan.";
  }catch(err){
    profileMessage.textContent=err.message;
    timetableMessage.textContent="Tidak dapat memuatkan jadual. Simpan dimatikan untuk melindungi rekod lama.";
    renderProfileReadiness();
  }
}

profileForm.addEventListener("submit", async event => {
  event.preventDefault();
  if(!teacherProfileState.loaded || timetableSaving || timetableImportSaving || profileSaving || schoolLogoSaving)return;
  const class_names=teacherClassLines();
  if(class_names.length>25) {
    profileMessage.textContent="Maksimum 25 kelas. Sila kurangkan senarai.";
    return;
  }
  const previous=JSON.parse(teacherProfileState.savedProfile||"{}");
  const previousCode=previous.school_code||"";
  const editedProfile={...profileEditorData(),class_names};
  const body={...editedProfile,version:teacherProfileState.profileVersion};
  const code=body.school_code;
  const manual=body.manual_school===true;
  const schoolChanged=code!==previousCode || manual!==Boolean(previous.manual_school);
  const saveLogo=manual ? Boolean(schoolLogoFile.files?.length) :
    Boolean(code && (schoolChanged || pendingSchoolLogoCode===code));
  const manualFile=saveLogo && schoolLogoFile.files?.[0];
  if(manualFile && !validSchoolLogoFile(manualFile)){
    profileMessage.textContent="Pilih imej PNG, JPG atau WebP maksimum 2 MB.";
    return;
  }
  const selectedPreview=schoolLogoSelection?.code===code ? schoolLogoSelection : null;
  profileSaving=true;
  updateAutoLogoButton();
  profileMessage.textContent="Menyimpan maklumat guru…";
  try {
    const manualLogo=manualFile ? await schoolLogoToPng(manualFile) : null;
    const result=await teacherApi("/api/web/teacher/profile","PUT",body);
    if(!result.saved || typeof result.version!=="string")throw new Error("Pengesahan simpan tidak lengkap.");
    teacherProfileState.profileVersion=result.version;
    teacherProfileState.timetableVersion=result.version;
    teacherProfileState.savedProfile=JSON.stringify(editedProfile);
    teacherProfileState.classNames=class_names;
    renderProfileReadiness();
    setTeacherIdentity(body);
    renderTeacherTimetable(timetableValueRows());
    if(typeof loadTeacherClasses==="function")loadTeacherClasses();
    profileMessage.textContent="Maklumat guru dan senarai kelas berjaya disimpan.";
    if(schoolChanged)clearStoredSchoolLogo();
    if(schoolChanged && !code)pendingSchoolLogoCode="";
    if(saveLogo){
      pendingSchoolLogoCode=code;
      try{
        if(manualLogo){
          await saveCandidateLogoToPrivateStorage(manualLogo,code,false,manual?result.version:"");
          if(schoolLogoFile.files?.[0]===manualFile)schoolLogoFile.value="";
        }else{
          const candidate=selectedPreview && !selectedPreview.signal.aborted
            ? await selectedPreview.ready
            : await fetchSchoolLogoCandidate("/api/web/teacher/school-logo-preview?"+new URLSearchParams({school_code:code}));
          if(candidate && !candidate.saved){
            const png=candidate.png || await schoolLogoToPng(candidate.blob,{catalog:true});
            await saveCandidateLogoToPrivateStorage(png,code,true);
          }
        }
        pendingSchoolLogoCode="";
      }catch(error){
        profileMessage.textContent="Maklumat guru disimpan. Logo belum dapat disimpan. Tekan Simpan Maklumat Guru untuk cuba lagi.";
        schoolLogoStatus.textContent=error.message;
      }
    }
    if(schoolChanged || saveLogo){
      if(pendingSchoolLogoCode!==code || !code)await loadSchoolLogo();
      if(schoolChoiceField.value===code)clearSchoolLogoSelection();
    }
  }catch(err){
    profileMessage.textContent=err.message;
  }finally{
    profileSaving=false;
    updateAutoLogoButton();
  }
});

timetableDay.addEventListener("change",updateTimetableDay);
timetableCopyDay.addEventListener("change",()=>{
  timetableCopyButton.disabled=!timetableCopyDay.value;
});

timetableBody.addEventListener("change",event=>{
  if(event.target.dataset.field==="day")updateTimetableDay();
  timetableMessage.textContent="Perubahan jadual belum disimpan.";
});

function nextTimetablePeriod(day, rows, classNames) {
  const latest=rows.filter(row=>row.day===day && row.end>row.start)
    .reduce((last,row)=>!last || row.end>=last.end ? row : last,null);
  if(!latest)return {day,start:"07:30",end:"08:00",class_name:classNames[0],subject:""};
  const minutes=time=>{
    const [hours,mins]=time.split(":").map(Number);
    return 60*hours+mins;
  };
  const start=minutes(latest.end),end=start+(start-minutes(latest.start));
  const nextEnd=end<1440
    ? String(Math.floor(end/60)).padStart(2,"0")+":"+String(end%60).padStart(2,"0")
    : "";
  return {day,start:latest.end,end:nextEnd,class_name:latest.class_name,subject:""};
}

timetableAddButton.addEventListener("click",() => {
  if(!teacherProfileState.loaded || timetableSaving || !timetableDay.value)return;
  if(!teacherProfileState.classNames.length){
    timetableMessage.textContent="Simpan sekurang-kurangnya satu kelas dalam profil dahulu.";
    return;
  }
  const rows=timetableValueRows();
  if(rows.length>=80){
    timetableMessage.textContent="Maksimum 80 waktu mengajar.";
    return;
  }
  rows.push(nextTimetablePeriod(timetableDay.value,rows,teacherProfileState.classNames));
  renderTeacherTimetable(rows);
  timetableBody.lastElementChild?.querySelector('[data-field="subject"]')?.focus();
  timetableMessage.textContent="Perubahan jadual belum disimpan.";
});

function copyTimetableDay(rows, source, target) {
  const original=rows.filter(row=>row.day===source);
  if(!source || !target || source===target || !original.length)return [];
  if(original.some(row=>!row.start || !row.end || row.start>=row.end || !row.class_name || !row.subject))
    throw new Error("Lengkapkan waktu "+source+" sebelum menyalin.");
  const copies=original.map(row=>({...row,day:target}));
  if(copies.some((row,i)=>[...rows,...copies.slice(0,i)].some(other=>overlappingTimetablePeriod(row,other))))
    throw new Error("Waktu bertindih pada "+target+". Semak masa sebelum menyalin.");
  if(rows.length+copies.length>80)throw new Error("Maksimum 80 waktu mengajar.");
  return copies;
}

timetableCopyButton.addEventListener("click",()=>{
  if(!teacherProfileState.loaded || timetableSaving)return;
  const rows=timetableValueRows();
  try{
    const copies=copyTimetableDay(rows,timetableCopyDay.value,timetableDay.value);
    if(!copies.length)return;
    renderTeacherTimetable([...rows,...copies]);
    timetableMessage.textContent=copies.length+" waktu disalin ke "+timetableDay.value+". Semak, kemudian simpan jadual.";
  }catch(error){
    timetableMessage.textContent=error.message;
  }
});

timetableSaveButton.addEventListener("click",async() => {
  if(!teacherProfileState.loaded || timetableSaving || timetableImportSaving || profileSaving)return;
  const entries=timetableValueRows();
  if(!entries.length && teacherProfileState.savedPeriods>0 &&
     !window.confirm("Ini akan mengosongkan jadual waktu yang disimpan. Teruskan?"))return;
  if(!entries.length && !teacherProfileState.savedPeriods){
    timetableMessage.textContent="Tambah waktu dahulu sebelum menyimpan.";
    return;
  }
  const invalid=entries.findIndex(row=>!row.start || !row.end || row.start>=row.end || !row.class_name || !row.subject);
  if(invalid>=0){
    timetableDay.value=entries[invalid].day;
    updateTimetableDay();
    timetableBody.rows[invalid].querySelector('[data-field="start"]')?.focus();
    timetableMessage.textContent="Lengkapkan masa, kelas dan subjek bagi waktu "+entries[invalid].day+".";
    return;
  }
  timetableSaving=true;
  timetableEditor.disabled=true;
  timetableSaveButton.disabled=true;
  timetableMessage.textContent="Menyimpan jadual waktu…";
  try{
    const result=await teacherApi("/api/web/teacher/timetable","PUT",{
      entries,version:teacherProfileState.timetableVersion,
    });
    if(!result.saved || typeof result.version!=="string")throw new Error("Pengesahan simpan tidak lengkap.");
    teacherProfileState.timetableVersion=result.version;
    teacherProfileState.profileVersion=result.version;
    teacherProfileState.savedTimetable=JSON.stringify(entries);
    teacherProfileState.savedPeriods=entries.length;
    renderProfileReadiness();
    timetableMessage.textContent=entries.length+" waktu berjaya disimpan. Jadual ini turut tersedia di Telegram.";
    window.cikgulajuProgressLoad?.();
  }catch(err){
    timetableMessage.textContent=err.message;
  }finally{
    timetableSaving=false;
    timetableEditor.disabled=false;
    timetableSaveButton.disabled=!teacherProfileState.loaded;
  }
});


function updateTimetableReaderButtons() {
  timetableReaderStart.disabled=!teacherProfileState.loaded || !timetableReaderFile.files.length ||
    timetableReadRequest!==null || timetableImportSaving;
  timetableReaderReview.hidden=!timetableReview;
  timetableReaderBack.disabled=timetableImportSaving;
  timetableReaderDismiss.disabled=timetableImportSaving;
  timetableReaderNext.disabled=timetableImportSaving;
}

function sameTimetablePeriod(first,second) {
  return first.day===second.day && first.start===second.start && first.end===second.end
    && first.class_name.toLowerCase()===second.class_name.toLowerCase()
    && first.subject.toLowerCase()===second.subject.toLowerCase();
}

function overlappingTimetablePeriod(first,second) {
  return first.day===second.day && first.start<second.end && second.start<first.end;
}

function renderUnclearTimetableCells(result) {
  const cells=result.unclear_cells||[];
  const count=result.uncertain||0;
  const messages={
    time:"Masa tidak dapat dikenal pasti",
    details:"Kelas dan subjek tidak dapat dikenal pasti",
    review:"Semak kelas atau subjek dalam senarai di atas",
  };
  timetableReaderUnclear.hidden=!count;
  timetableReaderUnclear.open=true;
  timetableReaderUnclearTitle.textContent=count+" petak kurang jelas";
  timetableReaderUnclearList.replaceChildren();
  for(const cell of cells){
    const item=document.createElement("li");
    item.textContent="Halaman "+cell.page+" · "+cell.day+
      (cell.start ? " "+cell.start+"–"+cell.end : "")+" · "+messages[cell.reason];
    timetableReaderUnclearList.append(item);
  }
  const remaining=count-cells.length;
  timetableReaderUnclearNote.hidden=remaining<=0;
  timetableReaderUnclearNote.textContent=remaining>0
    ? remaining+" petak lagi perlu disemak pada jadual asal."
    : "";
}

function timetableReviewGroup(row, index, field) {
  const value=field==="subject" ? row.subject_code || row.subject : row.class_name;
  return value ? value.toUpperCase() : "?" + index;
}

function reviewField(label) {
  const field=document.createElement("fieldset");
  const legend=document.createElement("legend");
  legend.textContent=label;
  field.append(legend);
  timetableReaderFields.append(field);
  return field;
}

function renderTimetableMappings(field) {
  const isSubject=field==="subject";
  const mappings=isSubject ? timetableReview.subjects : timetableReview.classes;
  const groups=new Map();
  timetableReview.rows.forEach((row,index)=>{
    const key=timetableReviewGroup(row,index,field);
    if(!groups.has(key))groups.set(key,{row,index,count:0});
    groups.get(key).count++;
  });
  for(const [key,{row,index,count}] of groups){
    const unknown=key.startsWith("?");
    const location=row.day+" · "+(row.start || "waktu "+(index+1));
    const label=isSubject ? row.subject_code || row.subject : row.class_name;
    const missing=isSubject ? "Subjek tidak dapat dibaca" : "Kod kelas tidak dapat dibaca";
    const group=reviewField(unknown ? missing+" · "+location : label+" · "+count+" waktu");
    group.dataset.key=key;
    if(isSubject){
      const suggested=row.subject_code===row.subject ? "" : row.subject;
      group.append(makeTimetableSubjectPicker(mappings.get(key) ?? suggested,index));
      group.querySelector("select").setAttribute("aria-label","Subjek "+(unknown ? location : label));
    }else{
      const input=document.createElement("input");
      input.type="text";
      input.maxLength=40;
      input.placeholder="Nama penuh kelas";
      input.setAttribute("aria-label","Nama penuh kelas "+(unknown ? location : label));
      const saved=Object.hasOwn(teacherProfileState.classAliases,key) ? teacherProfileState.classAliases[key] : "";
      input.value=mappings.get(key) ?? (saved || row.class_name);
      group.append(input);
    }
  }
}

function renderTimetableTimes() {
  timetableReview.rows.forEach((row,index)=>{
    const subject=timetableReview.subjects.get(timetableReviewGroup(row,index,"subject"));
    const className=timetableReview.classes.get(timetableReviewGroup(row,index,"class_name"));
    const incomplete=!className || !subject;
    const group=reviewField((index+1)+". "+(className || "Kelas belum diisi")+" · "+(subject || "Subjek belum dipilih"));
    const times=timetableReview.times[index] || row;
    const fields=document.createElement("div");
    fields.className="timetable-time-fields";
    const controls=[
      ["Hari",makeTimetableSelect(teacherDays,times.day,"day",null)],
      ["Mula",makeTimetableInput("time","start",times.start)],
      ["Tamat",makeTimetableInput("time","end",times.end)],
    ];
    for(const [label,control] of controls){
      const field=document.createElement("label");
      field.textContent=label;
      control.setAttribute("aria-label",label+" waktu "+(index+1));
      field.append(control);
      fields.append(field);
    }
    group.append(fields);
    const skip=document.createElement("input");
    skip.type="checkbox";
    skip.dataset.field="skip";
    skip.checked=incomplete || Boolean(times.skip && !times.incomplete);
    skip.disabled=incomplete;
    const label=document.createElement("label");
    label.append(skip," Abaikan waktu ini");
    group.append(label);
  });
}

function renderTimetableReadReport() {
  const current=JSON.parse(teacherProfileState.savedTimetable);
  timetableReview.base=teacherProfileState.savedTimetable;
  timetableReview.choices=[];
  timetableReaderReportRows.replaceChildren();
  for(const [index,raw] of timetableReview.rows.entries()){
    const {day,start,end,skip}=timetableReview.times[index];
    if(skip)continue;
    const row={day,start,end,
      class_name:timetableReview.classes.get(timetableReviewGroup(raw,index,"class_name")),
      subject:timetableReview.subjects.get(timetableReviewGroup(raw,index,"subject"))};
    const overlaps=current.map((period,i)=>overlappingTimetablePeriod(period,row) ? i : -1).filter(i=>i>=0);
    const duplicate=overlaps.some(i=>sameTimetablePeriod(current[i],row));
    const canUpdate=overlaps.length===1 && !duplicate;
    const previous=timetableReview.choices.find(choice=>sameTimetablePeriod(choice.row,row));
    const input=document.createElement("input");
    input.type="checkbox";
    input.checked=!previous && !overlaps.length &&
      !timetableReview.choices.some(choice=>choice.input.checked && overlappingTimetablePeriod(choice.row,row));
    input.disabled=Boolean(previous || (overlaps.length && !canUpdate));
    input.setAttribute("aria-label",(canUpdate ? "Kemas kini " : "Pilih ")+day+" "+start+" "+row.subject);
    const note=previous || duplicate ? "Pendua"
      : canUpdate ? "Tanda untuk kemas kini "+current[overlaps[0]].start+"–"+current[overlaps[0]].end+
        " · "+current[overlaps[0]].class_name+" · "+current[overlaps[0]].subject
      : overlaps.length ? "Bertindih dengan beberapa waktu sedia ada" : "Waktu baharu";
    const tr=document.createElement("tr");
    const cell=document.createElement("td");
    cell.append(input);
    tr.append(cell);
    for(const value of [day+" "+start+"–"+end,row.class_name,row.subject,note]){
      const td=document.createElement("td");
      td.textContent=value;
      tr.append(td);
    }
    timetableReaderReportRows.append(tr);
    timetableReview.choices.push({row,input,replace:canUpdate ? overlaps[0] : -1});
  }
}

function showTimetableStep(step) {
  const titles=["Sahkan Subjek","Sahkan Kelas","Sahkan Masa","Semak dan Simpan"];
  const instructions=[
    "Pilih nama subjek sekali bagi setiap kod. Petak tanpa bacaan subjek boleh dibiarkan kosong untuk diabaikan.",
    "Taip nama penuh sekali bagi setiap kod kelas. Petak tanpa kod kelas boleh dibiarkan kosong untuk diabaikan.",
    "Semak hari, masa mula dan masa tamat. Tandakan Abaikan waktu ini jika perlu.",
    "Pilih waktu yang hendak ditambah atau dikemas kini.",
  ];
  timetableReview.step=step;
  timetableReaderFields.replaceChildren();
  timetableReaderPreview.hidden=step!==3;
  timetableReaderBack.hidden=step===0;
  timetableReaderTitle.textContent=(step+1)+"/4 · "+titles[step];
  timetableReaderNote.textContent=instructions[step];
  timetableReaderNext.textContent=step===3 ? "Simpan Waktu Dipilih" : titles[step];
  timetableReaderFeedback.textContent="";
  if(step<2)renderTimetableMappings(step===0 ? "subject" : "class_name");
  else if(step===2)renderTimetableTimes();
  else renderTimetableReadReport();
  timetableReaderReview.hidden=false;
  timetableReaderTitle.focus();
}

function rememberTimetableStep() {
  const {step,subjects,classes}=timetableReview;
  const groups=[...timetableReaderFields.querySelectorAll("fieldset")];
  if(step===2){
    timetableReview.times=groups.map(group=>{
      const value=field=>group.querySelector('[data-field="'+field+'"]').value;
      return {day:value("day"),start:value("start"),end:value("end"),
        skip:group.querySelector('[data-field="skip"]').checked,
        incomplete:group.querySelector('[data-field="skip"]').disabled};
    });
    return;
  }
  for(const group of groups){
    if(step===0){
      const select=group.querySelector("select");
      subjects.set(group.dataset.key,select.value===timetableOtherSubject
        ? group.querySelector('[data-field="subject_custom"]').value.trim() : select.value);
    }else if(step===1){
      classes.set(group.dataset.key,group.querySelector("input").value.trim());
    }
  }
}

timetableReaderFile.addEventListener("change",()=>{
  timetableReadRequest?.abort();
  timetableReview=null;
  timetableReaderStatus.textContent="";
  updateTimetableReaderButtons();
});

timetableReaderStart.addEventListener("click",async()=>{
  const file=timetableReaderFile.files[0];
  if(!teacherProfileState.loaded || timetableReader.hidden || !file || timetableReadRequest || timetableImportSaving)return;
  if(file.size===0 || file.size>8*1024*1024){
    timetableReaderStatus.textContent="Pilih satu fail jadual berukuran maksimum 8 MB.";
    return;
  }
  const controller=new AbortController();
  timetableReadRequest=controller;
  timetableReview=null;
  updateTimetableReaderButtons();
  timetableReaderStatus.textContent="Sedang membaca jadual waktu…";
  const timeout=setTimeout(()=>controller.abort("timeout"),25000);
  try{
    const body=new FormData();
    body.append("timetable",file);
    const response=await fetch("/api/web/teacher/timetable/read",{
      method:"POST",credentials:"same-origin",cache:"no-store",body,signal:controller.signal,
      headers:{"Accept":"application/json"},
    });
    const result=await response.json().catch(()=>({}));
    if(!response.ok || !Array.isArray(result.entries) || !result.entries.length)
      throw new Error(result.error || "Jadual belum dapat dibaca. Cuba lagi.");
    if(controller.signal.aborted || timetableReader.hidden)return;
    timetableReview={rows:result.entries,subjects:new Map(),classes:new Map(),times:[]};
    const summary=[result.entries.length+" waktu dikesan."];
    if(result.uncertain)summary.push(result.uncertain+" petak kurang jelas.");
    if(result.unreadable_pages)summary.push(result.unreadable_pages+" halaman kurang jelas.");
    if(result.uncertain || result.unreadable_pages)summary.push("Semak jadual asal dan tambah waktu yang tertinggal.");
    timetableReaderStatus.textContent=summary.join(" ");
    renderUnclearTimetableCells(result);
    showTimetableStep(0);
  }catch(err){
    if(controller.signal.reason==="timeout"){
      timetableReaderStatus.textContent="Bacaan mengambil masa terlalu lama. Cuba satu halaman atau gambar yang lebih kecil.";
    }else if(!controller.signal.aborted){
      timetableReaderStatus.textContent=err.message;
    }
  }finally{
    clearTimeout(timeout);
    if(timetableReadRequest===controller)timetableReadRequest=null;
    updateTimetableReaderButtons();
  }
});

async function saveTimetableReview() {
  if(profileSaveButton.disabled || timetableSaveButton.disabled)return;
  const current=JSON.parse(teacherProfileState.savedTimetable);
  if(JSON.stringify(timetableValueRows())!==teacherProfileState.savedTimetable){
    timetableReaderFeedback.textContent="Simpan suntingan dalam Jadual Sedia Ada dahulu, kemudian semak pilihan import.";
    return;
  }
  if(timetableReview.base!==teacherProfileState.savedTimetable){
    renderTimetableReadReport();
    timetableReaderFeedback.textContent="Jadual sedia ada telah berubah. Semak semula pilihan waktu.";
    return;
  }
  const selected=timetableReview.choices.filter(choice=>choice.input.checked);
  if(!selected.length){
    timetableReaderFeedback.textContent="Pilih sekurang-kurangnya satu waktu.";
    return;
  }
  const replacements=selected.map(choice=>choice.replace).filter(index=>index>=0);
  const entries=current.filter((_,index)=>!replacements.includes(index)).concat(selected.map(choice=>choice.row));
  if(new Set(replacements).size!==replacements.length ||
     selected.some(({row})=>entries.some(other=>other!==row && overlappingTimetablePeriod(row,other)))){
    timetableReaderFeedback.textContent="Waktu yang dipilih bertindih. Semak pilihan atau kembali untuk betulkan masa.";
    return;
  }
  if(entries.length>80){
    timetableReaderFeedback.textContent="Maksimum 80 waktu dalam jadual.";
    return;
  }
  if(replacements.length && !window.confirm("Kemas kini "+replacements.length+" waktu sedia ada dan simpan jadual?"))return;
  const subjectAliases=Object.fromEntries(timetableReview.rows
    .filter(row=>row.subject_code && timetableReview.subjects.get(timetableReviewGroup(row,0,"subject")))
    .map(row=>[row.subject_code,timetableReview.subjects.get(timetableReviewGroup(row,0,"subject"))]));
  const classAliases=Object.fromEntries([...timetableReview.classes].filter(([key])=>!key.startsWith("?")));
  timetableImportSaving=true;
  timetableEditor.disabled=true;
  timetableReaderFile.disabled=true;
  timetableAddButton.disabled=true;
  profileSaveButton.disabled=true;
  timetableSaveButton.disabled=true;
  const controls=[...timetableBody.querySelectorAll("input, select, button")].filter(control=>!control.disabled);
  controls.forEach(control=>{control.disabled=true;});
  updateTimetableReaderButtons();
  timetableReaderFeedback.textContent="Menyimpan jadual…";
  try{
    const result=await teacherApi("/api/web/teacher/timetable/import","PUT",{
      changes:selected.map(({row,replace})=>({entry:row,replace:current[replace]||null})),
      subject_aliases:subjectAliases,class_aliases:classAliases,version:teacherProfileState.timetableVersion,
    });
    if(!result.saved || typeof result.version!=="string")throw new Error("Pengesahan simpan tidak lengkap.");
    teacherProfileState.profileVersion=result.version;
    teacherProfileState.timetableVersion=result.version;
    Object.assign(teacherProfileState.classAliases,classAliases);
    const classes=new Map(teacherProfileState.classNames.map(name=>[name.toLowerCase(),name]));
    const draftClasses=new Map(teacherClassLines().map(name=>[name.toLowerCase(),name]));
    const savedProfile=JSON.parse(teacherProfileState.savedProfile);
    for(const {class_name:name} of entries){
      if(!classes.has(name.toLowerCase())){
        classes.set(name.toLowerCase(),name);
        draftClasses.set(name.toLowerCase(),name);
      }
    }
    teacherProfileState.classNames=[...classes.values()];
    savedProfile.class_names=teacherProfileState.classNames;
    teacherProfileState.savedProfile=JSON.stringify(savedProfile);
    document.getElementById("profile-classes").value=[...draftClasses.values()].join("\n");
    renderTeacherTimetable(entries);
    teacherProfileState.savedTimetable=JSON.stringify(timetableValueRows());
    teacherProfileState.savedPeriods=entries.length;
    renderProfileReadiness();
    if(typeof loadTeacherClasses==="function")loadTeacherClasses();
    timetableReview=null;
    timetableReaderFile.value="";
    const message=selected.length+" waktu dipilih berjaya disimpan.";
    timetableMessage.textContent=message;
    timetableReaderStatus.textContent=message;
  }catch(err){
    timetableReaderFeedback.textContent=err.message;
  }finally{
    timetableImportSaving=false;
    timetableEditor.disabled=false;
    controls.forEach(control=>{control.disabled=false;});
    timetableReaderFile.disabled=!teacherProfileState.loaded;
    updateTimetableDay();
    profileSaveButton.disabled=!teacherProfileState.loaded;
    timetableSaveButton.disabled=!teacherProfileState.loaded;
    updateTimetableReaderButtons();
  }
}

timetableReaderNext.addEventListener("click",()=>{
  if(!timetableReview || timetableImportSaving)return;
  const {step,subjects,classes}=timetableReview;
  if(step===3){
    void saveTimetableReview();
    return;
  }
  rememberTimetableStep();
  if(step<2 && [...(step===0 ? subjects : classes)].some(([key,value])=>!key.startsWith("?") && !value)){
    timetableReaderFeedback.textContent=step===0 ? "Pilih nama bagi setiap subjek." : "Isi nama penuh bagi setiap kelas.";
    return;
  }
  if(step===2 && timetableReview.times.some(row=>!row.skip && (!row.start || !row.end || row.start>=row.end))){
    timetableReaderFeedback.textContent="Betulkan masa mula dan tamat atau abaikan waktu berkenaan.";
    return;
  }
  if(step===2 && timetableReview.times.every(row=>row.skip)){
    timetableReaderFeedback.textContent="Kekalkan sekurang-kurangnya satu waktu untuk disemak.";
    return;
  }
  showTimetableStep(step+1);
});

timetableReaderBack.addEventListener("click",()=>{
  if(!timetableReview || timetableImportSaving)return;
  rememberTimetableStep();
  showTimetableStep(timetableReview.step-1);
});

timetableReaderDismiss.addEventListener("click",()=>{
  if(timetableImportSaving)return;
  timetableReview=null;
  timetableReaderStatus.textContent="";
  updateTimetableReaderButtons();
  timetableReaderStart.focus();
});
