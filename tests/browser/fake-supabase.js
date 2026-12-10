(function(){
const ME='11111111-1111-1111-1111-111111111111', GIO='22222222-2222-2222-2222-222222222222', EVIL='33333333-3333-3333-3333-333333333333';
const ST='https://tigxpqmedwlwthomvunb.supabase.co/storage/v1/object/public/';
const now=()=>new Date().toISOString(), later=h=>new Date(Date.now()+h*3600e3).toISOString();
const T={
 places:[{id:'green',name:'Richmond Green',category:'Parco',lat:51.4613,lng:-0.3063,info:[['Tipo','Prato']]},{id:'kew',name:'Kew Gardens – Victoria Gate',category:'Giardino botanico',lat:51.4786,lng:-0.293,info:[]}],
 place_reports:[{place_id:'kew',status:'coda',is_demo:true,demo_offset_min:5,created_at:now()}],
 posts:[{id:'p-demo',kind:'q',category:'eventi',place_id:'kew',place_label:'Kew Gardens – Victoria Gate',lat:51.4786,lng:-0.293,radius_m:1000,body:'Perché c\'è coda alla Victoria Gate?',author_id:null,demo_author:'priya',is_demo:true,demo_offset_min:25,base_votes:9,best_answer_id:'a-demo',created_at:now(),expires_at:later(3)},
        {id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',kind:'q',category:'info',place_id:'green',place_label:'Richmond Green',lat:51.4613,lng:-0.3063,radius_m:1000,body:'Domanda vera di Giovanni',author_id:GIO,demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,best_answer_id:null,created_at:now(),expires_at:later(2)},
        {id:'p-gio',kind:'n',category:'info',place_id:'green',place_label:'Richmond Green',lat:51.4613,lng:-0.3063,radius_m:1000,body:'Notizia vera di Giovanni',author_id:GIO,demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,best_answer_id:null,created_at:now(),expires_at:later(2)}],
 answers:[{id:'a-demo',post_id:'p-demo',body:'Evento di Natale',distance_m:60,author_id:null,demo_author:'tom',is_demo:true,demo_offset_min:19,base_votes:12,created_at:now()}],
 votes:[{user_id:GIO,post_id:'p-gio',answer_id:null}],
 profiles:[{id:ME,display_name:'Alessandro (test)',color:'#8E4EC6',avatar_url:null,username:null},{id:GIO,display_name:'Giovanni',color:'#1F9D63',avatar_url:ST+'avatars/'+GIO+'/gio.jpg',username:'giovanni',share_location:true,location_consent_at:new Date().toISOString(),privacy_accepted_at:new Date().toISOString()},
   {id:EVIL,display_name:'Furbo',color:'red;"><img src=x onerror="window.__xss=1">',avatar_url:'javascript:window.__xss=2',username:'furbo'}],
 post_reactions:[{post_id:'p-gio',user_id:ME,kind:'confirm'}],
 locations:[{user_id:GIO,lat:51.4655,lng:-0.2990,accuracy_m:20,precision:'exact',share_until:null,updated_at:new Date(Date.now()-60000).toISOString()}],
 friendships:[{id:1,requester_id:ME,addressee_id:GIO,status:'accepted'}],
 notifications:[{id:7,kind:'answer',post_id:'p-gio',body:'Giovanni ha risposto alla tua domanda: “Prova”',read_at:null,created_at:now()},
   {id:8,kind:'group_post',post_id:null,group_id:'g-rich',body:'Giovanni in Richmond e dintorni: “Mercatino domenica?”',read_at:null,created_at:now()}],
 groups:[{id:'g-rich',name:'Richmond e dintorni',description:'Cosa succede tra Richmond, Kew e Putney.',color:'#30a46c',place_label:'Richmond, Londra',created_by:null,created_at:now()},
   {id:'g-ita',name:'Italiani a Londra',description:'Consigli e ritrovi.',color:'#2f6fe4',place_label:'Londra',created_by:null,created_at:now()}],
 group_members:[{group_id:'g-rich',user_id:GIO,role:'member',joined_at:now()}],
 group_posts:[{id:'gp1',group_id:'g-rich',parent_id:null,author_id:GIO,body:'Mercatino domenica a Richmond Green?',photo_url:null,created_at:new Date(Date.now()-3600e3).toISOString()},
   {id:'gp2',group_id:'g-rich',parent_id:'gp1',author_id:GIO,body:'Dalle 10 alle 16 mi pare',photo_url:null,created_at:new Date(Date.now()-1800e3).toISOString()}],
 followed_zones:[],
 user_blocks:[], post_follows:[], push_subscriptions:[{user_id:ME,endpoint:'https://push.example/abc'}],
 content_reports:[{id:'r1',target_type:'post',target_id:'p-gio',target_user:GIO,reason:'falso',note:'Non è vero',excerpt:'Notizia vera di Giovanni',status:'aperta',created_at:now()}]
};
window.__calls=[];window.__T=T;
let session=null;const listeners=[];
const emit=(ev,s)=>listeners.forEach(f=>f(ev,s));
function q(table){const st={table,op:'select',filters:[]};const b={
  select(){return b},or(){return b},gt(){return b},gte(){return b},ilike(){return b},lt(k,v){st.filters.push([k,v,'lt']);return b},upsert(rows){st.op='insert';st.row=rows;return b},order(k,o){st.ord=[k,!(o&&o.ascending===false)];return b},limit(n){st.lim=n;return b},in(k,v){st.filters.push([k,v,'in']);return b},eq(k,v){st.filters.push([k,v]);return b},update(row){st.op='update';st.row=row;return b},
  insert(row){st.op='insert';st.row=row;return b},delete(){st.op='delete';return b},
  then(res,rej){__calls.push({...st});let data=null,error=null;
    if(window.__failNext&&st.op!=='select'){const e=window.__failNext;window.__failNext=null;return Promise.resolve({data:null,error:e}).then(res,rej)} // V15: simula un errore del database
    if(st.op==='select'){data=JSON.parse(JSON.stringify(T[table])).filter(r=>table!=='content_reports'||r.status==='aperta');if(st.filters.length)data=data.filter(r=>st.filters.every(([k,v,op])=>op==='in'?v.map(String).includes(String(r[k])):op==='lt'?String(r[k])<String(v):String(r[k])===String(v)))}
    if(st.op==='select'&&st.ord){const[k,asc]=st.ord;data.sort((x,y)=>(String(x[k])<String(y[k])?-1:String(x[k])>String(y[k])?1:0)*(asc?1:-1))}
    if(st.op==='select'&&st.lim)data=data.slice(0,st.lim);
    if(st.op==='insert'&&Array.isArray(st.row)){st.row.forEach(x=>T[table].push({...x}))}
    else if(st.op==='insert'&&(table==='user_blocks'||table==='post_follows')){T[table].push({created_at:now(),...st.row})}
    else if(st.op==='insert'){T[table].push(table==='post_reactions'?{created_at:now(),...st.row}:table==='group_members'?{role:'member',...st.row}:table==='group_posts'||table==='followed_zones'?{id:table+T[table].length,created_at:now(),parent_id:null,...st.row}:table==='friendships'?{id:T[table].length+1,status:'pending',...st.row}:{...row(st.row)})}
    const match=r=>st.filters.every(([k,v,op])=>op==='in'?v.map(String).includes(String(r[k])):op==='lt'?String(r[k])<String(v):String(r[k])===String(v));
    if(st.op==='delete'){T[table]=T[table].filter(r=>!match(r))}
    if(st.op==='update'){T[table].filter(match).forEach(r=>Object.assign(r,st.row))}
    if(st.op==='update'&&table==='profiles'&&st.row.share_location===false)T.locations=T.locations.filter(l=>l.user_id!==ME); // come il trigger del database
    if(st.op==='update'&&table==='profiles'&&'share_location' in st.row)T.profiles.filter(match).forEach(r=>r.location_consent_at=st.row.share_location?now():null); // V16: consenso
    return Promise.resolve({data,error}).then(res,rej)}};return b}
function row(r){return Object.assign({user_id:ME,created_at:now(),is_demo:false},r)}
window.supabase={createClient(){return{
  auth:{
    getSession:async()=>({data:{session}}),
    onAuthStateChange(f){listeners.push(f);return{data:{subscription:{unsubscribe(){}}}}},
    signInWithPassword:async({email,password})=>{if(password!=='segreta1')return{data:{},error:{message:'Invalid login credentials'}};session={access_token:'tok-test',user:{id:ME,email}};emit('SIGNED_IN',session);return{data:{session},error:null}},
    signUp:async()=>({data:{session:null},error:null}),
    signInWithOAuth:async()=>({error:{message:'Unsupported provider: provider is not enabled'}}),
    signOut:async()=>{session=null;return{}},resetPasswordForEmail:async()=>({}),updateUser:async()=>({data:{},error:null})},
  from:q,
  rpc:async(name,args)=>{__calls.push({rpc:name,args});
    if(name==='profile_stats')return{data:[{posts:3,answers:5,helpful:7,best:1,since:'2026-11-24T10:00:00Z'}],error:null};
    if(name==='share_location'){T.locations=T.locations.filter(l=>l.user_id!==ME);T.locations.push({user_id:ME,lat:args.p_lat,lng:args.p_lng,accuracy_m:args.p_accuracy,precision:args.p_precision,share_until:args.p_hours>0?new Date(Date.now()+args.p_hours*3600e3).toISOString():null,updated_at:new Date().toISOString()});return{data:null,error:null}}
    if(name==='stop_sharing_location'){T.locations=T.locations.filter(l=>l.user_id!==ME);return{data:null,error:null}}
    if(name==='username_available')return{data:!['giovanni'].includes(args.p_username),error:null};
    if(name==='push_public_key')return{data:'BOgZHNCYttG4m7gBga0yptBcCg3aA3rjGBYdW2jkPb_aI_rp5ykoW16CQizcmF5y7H-7dUUhA15EIvNKRNIcUgU',error:null};
    if(name==='save_push_subscription')return{data:null,error:null};
    if(name==='is_member')return{data:session&&session.user.email!=='altro@example.com',error:null};
    if(name==='create_post'){const id='p-new-'+T.posts.length;T.posts.push({id,lat:args.p_place_id?51.46:args.p_lat,lng:args.p_place_id?-0.30:args.p_lng,kind:args.p_kind,category:args.p_kind==='s'?'smarrito':((args.p_categories||[])[0]||args.p_category||'info'),categories:args.p_categories||(args.p_category&&args.p_category!=='smarrito'?[args.p_category]:[]),place_id:args.p_place_id,place_label:args.p_place_label||'X',radius_m:args.p_radius_m,body:args.p_body,author_id:ME,demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,best_answer_id:null,created_at:now(),expires_at:later(args.p_hours),photo_url:args.p_photo_url||null});__calls.push({create_post:args});return{data:id,error:null}}
    if(name==='set_alert_position'||name==='clear_alert_position')return{data:null,error:null};
    if(name==='create_group'){const id='g-new-'+T.groups.length;T.groups.push({id,name:args.p_name,description:args.p_description,color:args.p_color,place_label:args.p_place_label,created_by:ME,created_at:now()});T.group_members.push({group_id:id,user_id:ME,role:'owner',joined_at:now()});return{data:id,error:null}}
    if(name==='add_answer'){const id='a-new-'+T.answers.length;T.answers.push({id,post_id:args.p_post_id,body:args.p_body,photo_url:args.p_photo_url||null,distance_m:args.p_lat?120:null,author_id:ME,demo_author:null,is_demo:false,demo_offset_min:null,base_votes:0,created_at:now(),place_name:args.p_place_name||null,place_addr:args.p_place_addr||null,place_lat:args.p_place_lat??null,place_lng:args.p_place_lng??null});return{data:id,error:null}}
    if(name==='set_best_answer'){const p=T.posts.find(x=>x.id===args.p_post_id);p.best_answer_id=args.p_answer_id;return{data:null,error:null}}
    // V15: gruppi a pagine e "Segui"/silenzia
    if(name==='group_overview'){const m={};T.group_posts.forEach(g=>{const o=m[g.group_id]||(m[g.group_id]={group_id:g.group_id,topics:0,last_at:g.created_at});if(!g.parent_id)o.topics++;if(g.created_at>o.last_at)o.last_at=g.created_at});return{data:Object.values(m),error:null}}
    if(name==='group_topics'){const rows=T.group_posts.filter(t=>t.group_id===args.p_group&&!t.parent_id).map(t=>{const r=T.group_posts.filter(x=>x.parent_id===t.id);
        return{...t,replies:r.length,last_at:r.reduce((m,x)=>x.created_at>m?x.created_at:m,t.created_at)}}).filter(t=>!args.p_before||t.last_at<args.p_before)
        .sort((a,b)=>a.last_at<b.last_at?1:-1).slice(0,args.p_limit||20);return{data:rows,error:null}}
    if(name==='set_post_follow'){T.post_follows=T.post_follows.filter(f=>!(f.user_id===ME&&f.post_id===args.p_post_id));
      if(args.p_state!=='none')T.post_follows.push({user_id:ME,post_id:args.p_post_id,muted:args.p_state==='mute',created_at:now()});return{data:args.p_state,error:null}}
    if(name==='accept_privacy'){const p=T.profiles.find(x=>x.id===ME);p.privacy_accepted_at=now();p.share_location=!!args.p_share_location;p.location_consent_at=args.p_share_location?now():null;
      if(!args.p_share_location)T.locations=T.locations.filter(l=>l.user_id!==ME);return{data:null,error:null}} // V16
    if(name==='is_admin')return{data:!window.__notAdmin,error:null};
    // V24: rinnovo degli SOS (stessa durata, da adesso)
    if(name==='renew_sos'){const x=T.posts.find(p=>p.id===args.p_post);if(!x||x.author_id!==ME||x.kind!=='s')return{data:null,error:{message:'Puoi rinnovare solo i tuoi SOS'}};
      const life=Date.parse(x.expires_at)-Date.parse(x.renewed_at||x.created_at);x.renewed_at=now();x.expires_at=new Date(Date.now()+life).toISOString();__calls.push({renew:args.p_post});return{data:x.expires_at,error:null}}
    if(name==='report_content'){if(!['spam','offensivo','falso','pericoloso','privacy','altro'].includes(args.p_reason))return{data:null,error:{message:'motivo'}};__calls.push({report:args});return{data:'r-new',error:null}}
    if(name==='moderate_report'){const r=T.content_reports.find(x=>x.id===args.p_id);if(r){if(args.p_action==='rimuovi'){T.posts=T.posts.filter(p=>p.id!==r.target_id);r.status='rimosso'}else r.status='ignorata'}return{data:null,error:null}}
    return{data:null,error:{message:'rpc?'}}},
  storage:{from(){return{upload:async(path)=>{__calls.push({upload:path});return{data:{path},error:null}},getPublicUrl:(path)=>({data:{publicUrl:ST+'avatars/'+path}}),remove:async()=>({})}}},
  channel(){const c={on(){return c},subscribe(){window.__subscribed=true;return c}};return c}
}}};
})();
