const API_BASE = 'https://mani-career-intelligence-api.onrender.com';
const $ = id => document.getElementById(id);
let tailored = null;
$('chooseFile').addEventListener('click', () => $('resumeFile').click());
$('dropzone').addEventListener('click', e => { if(e.target.id !== 'chooseFile') $('resumeFile').click(); });
$('resumeFile').addEventListener('change', async e => {
  const file=e.target.files[0]; if(!file)return; $('fileName').textContent=file.name;
  const fd=new FormData(); fd.append('file',file); $('status').textContent='Reading resume…';
  try{const r=await fetch(API_BASE+'/extract-resume',{method:'POST',body:fd});const d=await r.json();if(!r.ok)throw Error(d.detail||'Could not read file');$('resumeText').value=d.resume_text;$('status').textContent='Resume loaded';}
  catch(err){$('status').textContent='Upload failed';alert(err.message);}
});
$('generate').addEventListener('click', async()=>{
  const company=$('company').value.trim(), role=$('role').value.trim(), jd=$('jd').value.trim(), resume=$('resumeText').value.trim();
  if(!company||!role||jd.length<100||resume.length<200){alert('Please provide the company, target role, a complete job description and your master resume (at least 200 characters).');return;}
  $('generate').disabled=true;$('generate').textContent='Analysing your experience…';$('status').textContent='AI analysis in progress';
  try{const r=await fetch(API_BASE+'/tailor',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({company_name:company,target_role:role,job_description:jd,resume_text:resume})});const d=await r.json();if(!r.ok)throw Error(d.detail||'Generation failed');tailored=d;render(d,company,role);$('status').textContent='Review required';}
  catch(err){$('status').textContent='Could not generate';alert(err.message);}
  finally{$('generate').disabled=false;$('generate').textContent='✦ Analyse & tailor my resume';}
});
function render(d,company,role){$('empty').hidden=true;$('results').hidden=false;$('resultCompany').textContent=company;$('resultRole').textContent=role;$('assessment').textContent=d.match_assessment||'';$('matchedCount').textContent=(d.matched_keywords||[]).length;$('missingCount').textContent=(d.missing_keywords||[]).length;$('gapCount').textContent=(d.evidence_gaps||[]).length;$('matched').innerHTML=(d.matched_keywords||[]).map(x=>`<span>${esc(x)}</span>`).join('')||'<small>None identified</small>';$('missing').innerHTML=(d.missing_keywords||[]).map(x=>`<span>${esc(x)}</span>`).join('')||'<small>None identified</small>';$('gaps').innerHTML=(d.evidence_gaps||[]).map(x=>`<li>${esc(x)}</li>`).join('')||'<li>No additional evidence gaps reported.</li>';$('filename').textContent='Filename: '+d.filename+'.docx / .pdf';
 let h=`<h5>${esc(d.headline||role)}</h5><p>${esc(d.summary||'')}</p><h5>Core skills</h5><p>${(d.skills||[]).map(esc).join(' · ')}</p><h5>Professional experience</h5>`;for(const j of d.experience||[]){h+=`<h5>${esc(j.role)} — ${esc(j.employer)} (${esc(j.dates)})</h5><ul>${(j.bullets||[]).map(b=>`<li>${esc(b)}</li>`).join('')}</ul>`;}for(const [title,key] of [['Education','education'],['Certifications','certifications']]){if((d[key]||[]).length)h+=`<h5>${title}</h5><ul>${d[key].map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`;}$('preview').innerHTML=h;}
function esc(v){return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
async function download(kind){if(!tailored)return;const r=await fetch(API_BASE+'/download/'+kind,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(tailored)});if(!r.ok){const d=await r.json().catch(()=>({}));alert(d.detail||'Download failed');return;}const blob=await r.blob(),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=tailored.filename+'.'+(kind==='docx'?'docx':'pdf');a.click();URL.revokeObjectURL(url);}
$('downloadDocx').addEventListener('click',()=>download('docx'));$('downloadPdf').addEventListener('click',()=>download('pdf'));
