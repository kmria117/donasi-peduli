const $=s=>document.querySelector(s),rp=n=>'Rp '+Number(n||0).toLocaleString('id-ID');
const e=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fd=s=>s?new Date(s).toLocaleDateString('id-ID',{day:'numeric',month:'short',year:'numeric'}):'-';
let T=localStorage.t,U=JSON.parse(localStorage.u||'null'),WS=null;
const ST = {
  pending: ['Menunggu', 'warn'],
  verified: ['Terverifikasi', 'ok'],
  rejected: ['Ditolak', 'bad'],
  cancelled: ['Dibatalkan', 'mute'],
  active: ['Aktif', 'ok'],
  closed: ['Ditutup', 'mute'],
  distributed: ['Tersalurkan', 'ok']
};

const badge = s => {
  const status = ST[s] || [s || 'Tidak diketahui', 'mute'];
  return `<span class="badge ${status[1]}">${status[0]}</span>`;
};
function toast(m,t='ok'){const d=document.createElement('div');d.className='toast '+t;d.textContent=m;$('#toasts').append(d);setTimeout(()=>d.remove(),3800)}
async function api(p,o={}){const h={};if(T)h.Authorization='Bearer '+T;if(o.json){h['Content-Type']='application/json';o.body=JSON.stringify(o.json)}
 const r=await fetch('/api'+p,{...o,headers:h});const d=await r.json().catch(()=>({}));
 if(r.status===401&&T){logout();throw new Error(d.detail)}if(!r.ok)throw new Error(typeof d.detail==='string'?d.detail:'Permintaan gagal');return d}
function modal(title,body,submit,label='Simpan'){const m=document.createElement('div');m.className='overlay';
 m.innerHTML=`<form class="modal"><h3>${title}</h3>${body}<div class="actions"><button type="button" class="btn ghost" data-x>Batal</button><button class="btn">${label}</button></div></form>`;
 document.body.append(m);m.querySelector('[data-x]').onclick=()=>m.remove();
 m.querySelector('form').onsubmit=async ev=>{ev.preventDefault();const b=ev.submitter;b.disabled=true;try{await submit(new FormData(ev.target));m.remove()}catch(x){toast(x.message,'bad');b.disabled=false}}}
const ask=(msg,fn,label='Ya, lanjutkan')=>modal('Konfirmasi',`<p class="muted">${msg}</p>`,fn,label);
const inp=(l,n,v='',t='text',x='')=>`<label>${l}</label><input name="${n}" type="${t}" value="${e(v)}" ${x}>`;
const empty=(t,s='')=>`<div class="empty"><b>${t}</b><br>${s}</div>`;
const stat=(l,v,c='')=>`<div class="stat ${c}"><span>${l}</span><b>${v}</b></div>`;
const bars=r=>r.length?`<div class="legend"><span>■ <span style="color:var(--teal)">Terkumpul</span></span><span>■ <span style="color:var(--orange)">Disalurkan</span></span></div><div class="bars">${r.map(p=>{const m=Math.max(p.collected,1);return`<div><div class="lb row"><span>${e(p.name)}</span><span class="muted">${rp(p.collected)} / ${rp(p.distributed)}</span></div><div class="track"><i style="width:${p.collected/m*100}%;background:var(--teal)"></i></div><div class="track"><i style="width:${p.distributed/m*100}%;background:var(--orange)"></i></div></div>`}).join('')}</div>`:empty('Belum ada program');
const card=p=>`<article class="pcard"><div class="ph" ${p.photo?`style="background-image:url('${e(p.photo)}')"`:''}></div><div class="pb"><div class="row"><span class="tag">${e(p.category)}</span>${badge(p.status)}</div><h4>${e(p.name)}</h4><p class="muted sm">${e(p.location)}</p><p class="sm">${e((p.description||'').slice(0,95))}${(p.description||'').length>95?'…':''}</p><div class="bar"><i style="width:${Math.min(p.pct,100)}%"></i></div><div class="row sm"><b>${rp(p.collected)}</b><span class="muted">${p.pct}% dari ${rp(p.target)}</span></div><a class="btn" href="#/program/${p.id}">Lihat detail</a></div></article>`;
const proofLinks = l => `<div class="proofs">${l.map((f,i) => {
    const isPdf = f.startsWith('data:application/pdf') || f.toLowerCase().endsWith('.pdf');
    return `<a href="${e(f)}" target="_blank" rel="noopener">${isPdf ? 'Dokumen PDF' : 'Foto bukti'} ${i+1}</a>`;
}).join('')}</div>`;
const table=(h,rows,msg='Belum ada data')=>rows.length?`<div class="tw"><table><thead><tr>${h.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`:`<div class="panel">${empty(msg)}</div>`;
const head=(t,sub,act='')=>`<div class="head"><div><div class="crumb">${sub}</div><h1>${t}</h1></div><div>${act}</div></div>`;

const V={};
V.dashboard=async()=>{const d=await api('/dashboard');
 if(U.role==='admin')return head('Dashboard','Ringkasan')+(d.pending?`<div class="alert">${d.pending} donasi menunggu verifikasi. <a href="#/donations">Tinjau sekarang</a></div>`:'')+
 `<div class="stats">${stat('Program aktif',`${d.active} dari ${d.programs}`)}${stat('Donasi terverifikasi',rp(d.verified))}${stat('Dana disalurkan',rp(d.distributed))}${stat('Sisa saldo',rp(d.balance),'hi')}</div>
 <div class="grid2"><section class="panel"><h3>Rekap per program</h3>${bars(d.recap)}</section><section class="panel"><h3>Aktivitas terbaru</h3>${d.activity.length?d.activity.map(a=>`<div class="act"><b class="sm">${e(a.action)}</b> <span class="muted sm">oleh ${e(a.user)}</span><div class="muted sm">${e(a.detail)} · ${fd(a.at)}</div></div>`).join(''):empty('Belum ada aktivitas')}</section></div>`;
 return head(`Halo, ${e(U.name)}`,'Dashboard donatur')+`<div class="stats" style="grid-template-columns:repeat(3,1fr)">${stat('Total donasi saya',rp(d.total),'hi')}${stat('Program didukung',d.supported)}${stat('Donasi terverifikasi',d.verified)}</div>
 <div class="panel" style="margin-bottom:20px"><h3>Donasi terbaru</h3>${d.recent.length?table(['Program','Nominal','Status'],d.recent.map(x=>`<tr><td>${e(x.program)}</td><td>${rp(x.amount)}</td><td>${badge(x.status)}</td></tr>`)):empty('Anda belum berdonasi','Pilih program aktif untuk memulai.')}</div>
 <div class="row" style="margin-bottom:12px"><h3>Program yang sedang aktif</h3><a href="#/programs">Lihat semua</a></div><div class="pgrid">${d.active.map(card).join('')}</div>`};

V.programs=async()=>{
  const l=await api('/programs');
  return head(
    'Program bantuan',
    'Program',
    U.role==='admin'
      ? '<button class="btn" onclick="fundTransferForm()">Alokasi Dana</button> <button class="btn" onclick="programForm()">Tambah program</button>'
      : ''
  )+
  `<div class="pgrid">${l.length?l.map(card).join(''):empty('Belum ada program','Admin dapat menambahkan program baru.')}</div>`;
};V.program=async id=>{const p=await api('/programs/'+id),a=U.role==='admin',ok=p.status==='active';
 return head(e(p.name),`<a href="#/programs">Program</a> / Detail`,a?`<button class="btn ghost" onclick='programForm(${JSON.stringify(p).replace(/'/g,"&#39;")})'>Ubah</button> <button class="btn ${ok?'bad':''}" onclick="progStatus(${p.id},'${ok?'closed':'active'}')">${ok?'Tutup program':'Buka kembali'}</button>`:'')+
 `<div class="detail"><div><div class="hero" ${p.photo?`style="background-image:url('${e(p.photo)}')"`:''}></div>
 <div class="panel" style="margin-bottom:16px"><div class="row" style="justify-content:flex-start;margin-bottom:10px"><span class="tag">${e(p.category)}</span>${badge(p.status)}</div><dl class="kv"><dt>Lokasi</dt><dd>${e(p.location)}</dd><dt>Deskripsi</dt><dd>${e(p.description)}</dd><dt>Kebutuhan</dt><dd>${e(p.needs||'-')}</dd><dt>Periode</dt><dd>${fd(p.start_date)} – ${fd(p.deadline)}</dd></dl></div>
 <div class="panel"><h3>Riwayat penyaluran</h3>${p.distributions.length?p.distributions.map(x=>`<div class="act"><div class="row"><b>${e(x.recipient)}</b><b>${rp(x.amount)}</b></div><div class="muted sm">${e(x.aid_type)} · ${fd(x.date)} · ${e(x.location||'')}</div>${x.note?`<div class="sm">${e(x.note)}</div>`:''}${proofLinks(x.proofs)}</div>`).join(''):empty('Belum ada penyaluran','Dana yang sudah diverifikasi akan disalurkan bertahap.')}</div></div>
 <aside class="panel" style="align-self:start"><h3>Progres pengumpulan</h3><b style="font-size:24px;color:var(--navy)">${rp(p.collected)}</b><div class="muted sm" style="margin:2px 0 10px">terkumpul dari target ${rp(p.target)}</div><div class="bar"><i style="width:${Math.min(p.pct,100)}%"></i></div><div class="muted sm" style="margin:6px 0 14px">${p.pct}% tercapai</div>
 <dl class="kv" style="grid-template-columns:100px 1fr"><dt>Disalurkan</dt><dd>${rp(p.distributed)}</dd><dt>Sisa saldo</dt><dd>${rp(p.balance)}</dd></dl>
 ${U.role==='donor'?(ok?`<button class="btn" style="width:100%;margin-top:16px" onclick="donateForm(${p.id},'${e(p.name).replace(/'/g,'')}')">Donasi sekarang</button>`:'<p class="muted sm">Program ditutup dan tidak menerima donasi baru.</p>'):''}</aside></div>`};
V.donations=async()=>{const q=new URLSearchParams(location.hash.split('?')[1]||''),a=U.role==='admin',l=await api('/donations?'+q),progs=a?await api('/programs'):[];
 const sel=(k,o)=>`<select onchange="filt('${k}',this.value)">${o.map(([v,t])=>`<option value="${v}" ${q.get(k)==v?'selected':''}>${t}</option>`).join('')}</select>`;
 return head(a?'Donasi masuk':'Riwayat donasi','Donasi')+`<div class="tools">${sel('status',[['','Semua status'],...Object.keys(ST).slice(0,4).map(k=>[k,ST[k][0]])])}${a?sel('program_id',[['','Semua program'],...progs.map(p=>[p.id,p.name])]):''}</div>`+
 table(['Tanggal',a?'Donatur':'',  'Program','Nominal','Metode','Status','Aksi'].filter(Boolean),l.map(d=>`<tr><td>${fd(d.created_at)}</td>${a?`<td>${e(d.donor)}</td>`:''}<td>${e(d.program)}</td><td>${rp(d.amount)}</td><td>${e(d.method)}</td><td>${badge(d.status)}</td><td>${d.proof?`<a href="${e(d.proof)}" target="_blank">Bukti</a> `:''}${d.status==='pending'?(a?`<button class="btn s" onclick="donAct(${d.id},'verify')">Verifikasi</button> <button class="btn s bad" onclick="donAct(${d.id},'reject')">Tolak</button>`:`<button class="btn s ghost" onclick="donAct(${d.id},'cancel')">Batalkan</button>`):''}</td></tr>`),'Belum ada donasi yang cocok')};
V.recipients=async()=>{const l=await api('/recipients'),G={A:'ok',B:'ok',C:'warn',D:'bad'};
 return head('Penerima bantuan','Penerima','<button class="btn" onclick="recForm()">Tambah penerima</button>')+table(['Nama','Lokasi','Kontak','Kebutuhan','Kelengkapan data (AI)','Aksi'],l.map(r=>`<tr><td>${e(r.name)}</td><td>${e(r.location)}</td><td>${e(r.contact)}</td><td>${e(r.need_type)}</td><td><span class="badge ${G[r.evaluation.grade]}">Nilai ${r.evaluation.grade} · ${Math.round(r.evaluation.similarity_score*100)}%</span><div class="muted sm">${e(r.evaluation.notes)}</div></td><td><button class="btn s ghost" onclick='recForm(${JSON.stringify(r).replace(/'/g,"&#39;")})'>Ubah</button> <button class="btn s bad" onclick="recDel(${r.id})">Hapus</button></td></tr>`),'Belum ada penerima. Tambahkan penerima pertama.')};

V.distributions = async () => {
  const l = await api('/distributions');
  const a = U.role === 'admin';

  return head(
    a ? 'Penyaluran bantuan' : 'Transparansi penyaluran',
    'Penyaluran',
    a ? '<button class="btn" onclick="distForm()">Catat penyaluran</button>' : ''
  ) + table(
    [
      'Tanggal',
      'Program',
      'Penerima',
      'Jenis bantuan',
      'Bentuk',
      'Detail barang',
      'Nominal',
      'Petugas',
      'Status',
      'Bukti'
    ],
    l.map(x => `
      <tr>
        <td>${fd(x.date)}</td>
        <td>${e(x.program)}</td>
        <td>${e(x.recipient)}</td>
        <td>${e(x.aid_type)}</td>
        <td>${x.distribution_type === 'goods' ? 'Barang' : 'Uang'}</td>
        <td>
          ${x.distribution_type === 'goods'
            ? `${e(x.item_name || '-')} (${e(x.quantity ?? '-')})`
            : '-'}
        </td>
        <td>${rp(x.amount)}</td>
        <td>${e(x.officer || '-')}</td>
        <td>${badge(x.status)}</td>
        <td>${proofLinks(x.proofs || [])}</td>
      </tr>
    `),
    'Belum ada penyaluran tercatat'
  );
};
V.audit=async()=>{const d=await api('/audit'),m=d.memory;
 return head('Audit log','Sistem')+`<div class="stats">${stat('Request tercatat',m.total)}${stat('Status 200',m.by_status[200]||0)}${stat('Status 404',m.by_status[404]||0)}${stat('Alamat IP unik',m.unique_ips)}</div>`+table(['Waktu','Pengguna','Aksi','Detail','IP'],d.logs.map(l=>`<tr><td>${fd(l.created_at)}</td><td>${e(l.user)}</td><td>${e(l.action)}</td><td>${e(l.detail)}</td><td>${e(l.ip)}</td></tr>`),'Belum ada aktivitas')};

// ---- aksi ----
const refresh=()=>route();
window.filt=(k,v)=>{const q=new URLSearchParams(location.hash.split('?')[1]||'');v?q.set(k,v):q.delete(k);location.hash='#/donations?'+q};
window.donAct=(id,a)=>ask({verify:'Verifikasi donasi ini? Dana akan masuk ke saldo program.',reject:'Tolak donasi ini? Tindakan tidak dapat dibatalkan.',cancel:'Batalkan donasi ini?'}[a],async()=>{await api(`/donations/${id}/${a}`,{method:'POST'});toast('Status donasi diperbarui');refresh()});
window.progStatus=(id,s)=>ask(s==='closed'?'Tutup program ini? Program tidak akan menerima donasi baru.':'Buka kembali program ini?',async()=>{await api(`/programs/${id}/status?status=${s}`,{method:'POST'});toast('Status program diperbarui');refresh()});
window.recDel=id=>ask('Hapus penerima ini?',async()=>{await api('/recipients/'+id,{method:'DELETE'});toast('Penerima dihapus');refresh()});
const recipientOptions = {
  'Bencana Alam': [
    'Korban banjir',
    'Korban gempa',
    'Korban kebakaran',
    'Korban tanah longsor'
  ],
  'Pendidikan': [
    'Siswa kurang mampu',
    'Mahasiswa kurang mampu',
    'Anak putus sekolah'
  ],
  'Kesehatan': [
    'Pasien kurang mampu',
    'Keluarga pasien'
  ],
  'Bantuan Sosial': [
    'Keluarga kurang mampu',
    'Lansia',
    'Anak yatim/piatu',
    'Penyandang disabilitas'
  ],
  'Kebutuhan Pokok': [
    'Keluarga prasejahtera',
    'Masyarakat terdampak krisis pangan'
  ]
};

const needOptions = {
  'Bencana Alam': [
    'Makanan',
    'Pakaian',
    'Selimut',
    'Obat-obatan',
    'Tempat tinggal sementara'
  ],
  'Pendidikan': [
    'Biaya pendidikan',
    'Buku',
    'Seragam',
    'Alat tulis'
  ],
  'Kesehatan': [
    'Biaya pengobatan',
    'Obat-obatan',
    'Alat kesehatan'
  ],
  'Bantuan Sosial': [
    'Biaya hidup',
    'Perlengkapan harian',
    'Kebutuhan khusus'
  ],
  'Kebutuhan Pokok': [
    'Beras',
    'Minyak goreng',
    'Gula',
    'Telur',
    'Paket sembako'
  ]
};
window.programForm = p => {
  p = p || {};

  modal(
    p.id ? 'Ubah program' : 'Tambah program',

    `${inp('Nama program','name',p.name,'text','required minlength=3')}
    <label>Kategori</label>
    <select name="category">
      ${['Bencana Alam','Pendidikan','Kesehatan','Bantuan Sosial','Kebutuhan Pokok'].map(c=>`<option ${p.category==c?'selected':''}>${c}</option>`).join('')}
    </select>
    ${inp('Lokasi','location',p.location,'text','required')}
    <label>Deskripsi</label>
    <textarea name="description" rows="3" required minlength="10">${e(p.description)}</textarea>
    ${inp('Kebutuhan bantuan','needs',p.needs)}
    ${inp('Target dana (Rp)','target',p.target,'number','required min=1')}
    <div class="two">
      <div>${inp('Tanggal mulai','start_date',p.start_date,'date','required')}</div>
      <div>${inp('Batas waktu','deadline',p.deadline,'date','required')}</div>
    </div>
    <label>Foto program (opsional)</label>
    <input type="file" name="photo" accept=".jpg,.jpeg,.png,.webp">`,

    async f => {
      const file = f.get('photo');
      if (!file || !file.name) f.delete('photo');

      await api(p.id ? '/programs/'+p.id : '/programs', {
        method: p.id ? 'PUT' : 'POST',
        body: f
      });

      toast('Program disimpan');
      refresh();
    }
  );
};

window.recForm = async r => {
  r = r || {};
  const ps = await api('/programs');

  modal(
    r.id ? 'Ubah penerima' : 'Tambah penerima',

    `
    <label>Program bantuan</label>
    <select name="program_id" required>
      <option value="">Pilih program</option>
      ${ps.map(p => `
        <option value="${p.id}" ${r.program_id == p.id ? 'selected' : ''}>
          ${e(p.name)} - ${e(p.category)}
        </option>
      `).join('')}
    </select>
    ` +

    inp(
      'Nama penerima / kelompok',
      'name',
      r.name,
      'text',
      "required minlength=\"3\" maxlength=\"100\" pattern=\"[A-Za-zÀ-ÖØ-öø-ÿ]+([ '-][A-Za-zÀ-ÖØ-öø-ÿ]+)*\" title=\"Nama hanya boleh berisi huruf, spasi, tanda hubung, atau apostrof\""
    ) +

    inp('Lokasi', 'location', r.location) +

    inp(
      'Nomor HP penerima/keluarga/penanggung jawab',
      'contact',
      r.contact,
      'tel',
      'required pattern="(?:08|\\+628)[1-9][0-9]{7,10}" title="Gunakan nomor HP Indonesia yang valid, misalnya 081234567890 atau +6281234567890"'
    ) +

    `
    <label>Kategori penerima</label>
    <select name="recipient_type" required>
        <option value="">Pilih kategori penerima</option>
    </select>

    <label>Jenis kebutuhan</label>
    <select name="need_type" required>
        <option value="">Pilih jenis kebutuhan</option>
    </select>
    ` +
    inp('Alasan menerima bantuan', 'reason', r.reason) +
    inp('Keterangan', 'note', r.note),

    async f => {
      await api(
        r.id ? '/recipients/' + r.id : '/recipients',
        {
          method: r.id ? 'PUT' : 'POST',
          json: Object.fromEntries(f)
        }
      );

      toast('Penerima disimpan');
      refresh();
    }
      );

  const form = document.querySelector('.overlay:last-child form');
  const programSelect = form.querySelector('[name="program_id"]');
  const recipientSelect = form.querySelector('[name="recipient_type"]');
  const needSelect = form.querySelector('[name="need_type"]');

  const fillOptions = (select, options, placeholder, current = '') => {
    select.innerHTML =
      `<option value="">${placeholder}</option>` +
      options.map(x => `<option value="${e(x)}">${e(x)}</option>`).join('');

    if (options.includes(current)) select.value = current;
  };

  const updateOptions = (keepCurrent = false) => {
    const program = ps.find(p => String(p.id) === programSelect.value);
    const category = program?.category;

    fillOptions(
      recipientSelect,
      recipientOptions[category] || [],
      'Pilih kategori penerima',
      keepCurrent ? r.recipient_type : ''
    );

    fillOptions(
      needSelect,
      needOptions[category] || [],
      'Pilih jenis kebutuhan',
      keepCurrent ? r.need_type : ''
    );
  };

  updateOptions(true);
  programSelect.addEventListener('change', () => updateOptions(false));
};

window.donateForm=(id,name)=>modal('Donasi untuk '+name,`${inp('Nominal (Rp)','amount','','number','required min=10000')}<label>Metode pembayaran</label><select name="method" onchange="this.form.amount.min=({transfer:10000,'e-wallet':1000,tunai:1000})[this.value]"><option value="transfer">Transfer manual</option><option value="e-wallet">E-wallet</option><option value="tunai">Tunai</option></select><label>Bukti pembayaran (JPG, PNG, PDF)</label><input type="file" name="proof" accept=".jpg,.jpeg,.png,.pdf" required>`,async f=>{f.append('program_id',id);await api('/donations',{method:'POST',body:f});toast('Donasi terkirim. Menunggu verifikasi admin.');location.hash='#/donations'},'Kirim donasi');

window.fundTransferForm = async () => {
  const ps = await api('/programs');

  const sources = ps.filter(p =>
    Number(p.target_fulfillment || 0) > Number(p.target) &&
    Number(p.balance) > 0
  );

  const destinations = ps.filter(p => p.status === 'active');

  if (!sources.length) {
    toast('Belum ada program dengan surplus dana.', 'bad');
    return;
  }

  if (!destinations.length) {
    toast('Belum ada program tujuan yang aktif.', 'bad');
    return;
  }

  modal(
    'Alokasi Dana Antarprogram',
    `
      <p class="muted sm">
        Dana hanya boleh dialokasikan jika ketentuan donatur mengizinkan
        pengalihan dana ke program lain.
      </p>

      <label>Program sumber (memiliki surplus)</label>
      <select name="source_program_id" required>
        ${sources.map(p => `
          <option value="${p.id}">
            ${e(p.name)} — saldo ${rp(p.balance)}
          </option>
        `).join('')}
      </select>

      <label>Program tujuan (harus aktif)</label>
      <select name="destination_program_id" required>
        ${destinations.map(p => `
          <option value="${p.id}">
            ${e(p.name)} — kebutuhan ${rp(p.remaining)}
          </option>
        `).join('')}
      </select>

      ${inp('Jumlah alokasi (Rp)', 'amount', '', 'number', 'required min=1')}
      ${inp('Catatan alokasi', 'note', '', 'text')}
    `,
    async f => {
      await api('/fund-transfers', {
        method: 'POST',
        body: f
      });

      toast('Alokasi dana berhasil disimpan.');
      refresh();
    },
    'Alokasikan dana'
  );
};

window.distForm = async () => {
  const [ps, rs] = await Promise.all([
    api('/programs'),
    api('/recipients')
  ]);

  modal(
    'Catat penyaluran',
    `
    <label>Program</label>
    <select name="program_id" required>
      ${ps.map(p => `<option value="${p.id}">${e(p.name)} (saldo ${rp(p.balance)})</option>`).join('')}
    </select>

    <label>Penerima</label>
    <select name="recipient_id" required>
      ${rs.map(r => `<option value="${r.id}">${e(r.name)}</option>`).join('')}
    </select>

    <label>Bentuk penyaluran</label>
    <select name="distribution_type" id="distribution_type" required>
      <option value="money">Uang</option>
      <option value="goods">Barang</option>
    </select>

    <div id="goods-fields" hidden>
      ${inp('Nama barang','item_name','','text','minlength=2')}
      ${inp('Jumlah barang','quantity','','number','min=1')}
    </div>

    ${inp('Jenis bantuan','aid_type','','text','required')}
    ${inp('Nilai penyaluran (Rp)','amount','','number','required min=1')}

    <div class="two">
      <div>${inp('Tanggal','date',new Date().toISOString().slice(0,10),'date','required')}</div>
      <div>${inp('Lokasi','location')}</div>
    </div>

    ${inp('Catatan','note')}

    <label>Bukti dokumentasi (wajib)</label>
    <input type="file" name="proofs" accept=".jpg,.jpeg,.png,.pdf" multiple required>
    `,
    async f => {
      if (f.get('distribution_type') === 'money') {
        f.delete('item_name');
        f.delete('quantity');
      }

      await api('/distributions', {
        method: 'POST',
        body: f
      });

      toast('Penyaluran tercatat');
      refresh();
    }
  );

  const type = document.querySelector('#distribution_type');
  const fields = document.querySelector('#goods-fields');
  const item = document.querySelector('[name="item_name"]');
  const qty = document.querySelector('[name="quantity"]');

  type.onchange = () => {
    const goods = type.value === 'goods';
    fields.hidden = !goods;
    item.required = goods;
    qty.required = goods;
  };
};

// ---- shell ----
const NAV={admin:[['dashboard','Dashboard'],['programs','Program bantuan'],['donations','Donasi'],['recipients','Penerima'],['distributions','Penyaluran'],['audit','Audit log']],donor:[['dashboard','Dashboard'],['programs','Program bantuan'],['donations','Riwayat donasi'],['distributions','Transparansi']]};
function logout(){localStorage.clear();T=U=null;WS&&WS.close();route()}window.logout=logout;
function loginView(){$('#app').innerHTML=`<div class="login"><div class="panel"><div class="brand" style="color:var(--navy);padding-left:0"><i></i>Donasi Peduli</div><h1>Masuk ke akun</h1><p class="muted sm">Catat donasi dan pantau penyalurannya secara transparan.</p>

<div class="tabs"><button class="on" data-m="login">Masuk</button><button data-m="register">Daftar donatur</button></div><form id="lf"><div id="nm" hidden>${inp('Nama lengkap','name','','text','minlength=3')}</div>${inp('Email','email','','email','required')}${inp('Password','password','','password','required minlength=6')}<button class="btn" style="width:100%;margin-top:18px">Masuk</button></form></div></div>`;
let mode='login';document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{mode=b.dataset.m;document.querySelectorAll('.tabs button').forEach(x=>x.classList.toggle('on',x==b));$('#nm').hidden=mode==='login';$('#lf .btn').textContent=mode==='login'?'Masuk':'Daftar'});
 $('#lf').onsubmit=async ev=>{ev.preventDefault();try{const d=await api('/auth/'+mode,{method:'POST',json:Object.fromEntries(new FormData(ev.target))});T=localStorage.t=d.token;U=d.user;localStorage.u=JSON.stringify(U);location.hash='#/dashboard';route()}catch(x){toast(x.message,'bad')}}}
const wsHistory = [];
function connectWS(){
  if(WS || !U) return;

  try {
     
    const wsUrl = location.hostname === "localhost" || location.hostname === "127.0.0.1"
  ? "ws://localhost:3001"
  : "wss://donasi-peduli-ws.kameriakame0.workers.dev";

WS = new WebSocket(wsUrl);
  } catch {
    return;
  }

  WS.onopen = () => setWS(true);

  WS.onclose = () => {
    WS = null;
    setWS(false);
    setTimeout(connectWS, 5000);
  };

  WS.onmessage = m => {
    const d = JSON.parse(m.data);
    const history = $('#ws-history');
    if (history) {
    const item = document.createElement('li');
    const time = document.createElement('span');

    time.textContent = new Date(d.ts || Date.now()).toLocaleTimeString('id-ID');
    item.append(time, ' ' + (d.message || 'Status client diperbarui'));

    history.prepend(item);

    while (history.children.length > 10) {
        history.lastElementChild.remove();
    }
    }

    const o = $('#online');
    if(o) o.textContent = d.online + ' online';

    const w = $('#wst');
    if(w && d.ts){
      w.textContent = 'Real-time aktif · ' +
        new Date(d.ts).toLocaleTimeString('id-ID');
    }

    if(d.type === 'push'){
      const p = $('#push-message');
      if(p) p.textContent = ' · ' + d.message;
    }

    if(d.type === 'notification'){
      toast(d.message);
      refresh();
    }
  };
}

const setWS = v => {
  const d = $('#wsd');
  if(d){
    d.classList.toggle('on', v);
    $('#wst').textContent = v
      ? 'Real-time aktif'
      : 'Real-time terputus';
  }
};
async function route(){if(!U)return loginView();const [,page='dashboard',id]=location.hash.split('?')[0].split('/'),nav=NAV[U.role];
 if(!$('.shell')){$('#app').innerHTML=`<div class="shell"><aside class="side"><div class="brand"><i></i>Donasi Peduli</div>${nav.map(([k,t])=>`<a href="#/${k}" data-k="${k}">${t}</a>`).join('')}</aside><div><header class="top"><button class="menu" onclick="$('.side').classList.toggle('open')">☰</button><span class="muted sm"><i class="dot" id="wsd"></i><span id="wst">Menghubungkan…</span> · <span id="online"></span>
<span id="push-message" class="muted"></span>
<details id="ws-history-box">
  <summary>Riwayat pesan</summary>
  <ol id="ws-history"></ol>
</details></span><div class="who"><span class="sm"><b>${e(U.name)}</b> <span class="muted">${U.role==='admin'?'Admin':'Donatur'}</span></span><button class="btn ghost s" onclick="logout()">Keluar</button></div></header><main id="main"></main></div></div>`;connectWS()}
 document.querySelectorAll('.side a').forEach(a=>a.classList.toggle('on',a.dataset.k===(page==='program'?'programs':page)));$('.side').classList.remove('open');
 const adminOnly=['recipients','audit'];if(!V[page]||(adminOnly.includes(page)&&U.role!=='admin'))return location.hash='#/dashboard';
 $('#main').innerHTML='<p class="muted">Memuat data…</p>';try{$('#main').innerHTML=await V[page](id)}catch(x){$('#main').innerHTML=`<div class="panel">${empty('Data gagal dimuat',e(x.message))}</div>`}}
addEventListener('hashchange',()=>route());route();

