let socket=null,currentUser=null,activeConversation=null;
const pendingKey=()=>`rtms_pending_${(currentUser||"guest").toLowerCase()}`;
function loadPending(){try{return JSON.parse(localStorage.getItem(pendingKey())||"[]")}catch(_){return []}}
function savePending(items){localStorage.setItem(pendingKey(),JSON.stringify(items))}
// Protocol 2: P2|id|sender|conversation|timestamp|body (last two percent-encoded).
function makePayload(m){if(m.protocol!=="compact")return m;return {protocol:"compact",packet:["P2",m.message_id,m.sender,m.conversation_id,encodeURIComponent(m.timestamp),encodeURIComponent(m.body)].join("|")}}
function readPayload(d){if(typeof d!=="string")return d;const p=d.split("|");return {message_id:p[1],sender:p[2],conversation_id:p[3],timestamp:decodeURIComponent(p[4]),body:decodeURIComponent(p[5]),protocol:"compact"}}
// Round-trip time on this device's clock (send -> own new_message), logged to the console.
const sentAt=new Map();
function logRoundTrip(m){const start=sentAt.get(m.message_id);if(start===undefined)return;sentAt.delete(m.message_id);console.log(`RTT ${m.protocol}: ${(performance.now()-start).toFixed(1)} ms`)}
// The server rejected a message: stop retrying it and show that it failed.
function failPending(id){if(!id)return;savePending(loadPending().filter(m=>m.message_id!==id));setMessageStatus(id,"Failed")}
// Retry anything not yet acknowledged; the server ignores repeated IDs.
setInterval(()=>flushPending(),5000);
function setMessageStatus(id,status){const box=document.querySelector(`[data-mid="${esc(id)}"]`);if(!box)return;let meta=box.querySelector(".meta");if(meta){meta.textContent=meta.textContent.replace(/ · (Pending|Sending|Sent|Delivered|Failed)$/,"" )+` · ${status}`}}
function flushPending(){if(!socket?.connected||!currentUser)return;const items=loadPending();items.forEach(m=>{setMessageStatus(m.message_id,"Sending");socket.emit("send_message",makePayload(m))})}
function removePending(id){const items=loadPending().filter(m=>String(m.message_id)!==String(id));savePending(items);setMessageStatus(id,"Sent")}
const $=id=>document.getElementById(id);
function uuid(){if(window.crypto&&crypto.randomUUID)return crypto.randomUUID();const b=new Uint8Array(16);(window.crypto&&crypto.getRandomValues)?crypto.getRandomValues(b):b.forEach((_,i)=>b[i]=Math.random()*256);b[6]=(b[6]&15)|64;b[8]=(b[8]&63)|128;const h=[...b].map(x=>x.toString(16).padStart(2,"0")).join("");return `${h.slice(0,8)}-${h.slice(8,12)}-${h.slice(12,16)}-${h.slice(16,20)}-${h.slice(20)}`}
function b64url(text){const bytes=new TextEncoder().encode(text);let bin="";bytes.forEach(x=>bin+=String.fromCharCode(x));return btoa(bin).replace(/\+/g,"-").replace(/\//g,"_")}
const esc=v=>(window.CSS&&CSS.escape)?CSS.escape(v):String(v).replace(/"/g,'\\"');
async function api(url,options={}){const response=await fetch(url,{credentials:"same-origin",headers:{"Content-Type":"application/json"},...options});const data=await response.json().catch(()=>({}));if(!response.ok)throw Error(data.error||`Request failed (${response.status})`);return data}
function showError(id,message=""){$(id).textContent=message}
function enterChat(username){currentUser=username;$("authPanel").classList.add("hidden");$("chatPanel").classList.remove("hidden");$("currentUser").textContent=username;connectSocket();refreshSidebar()}
async function authenticate(url,form){try{const data=await api(url,{method:"POST",body:JSON.stringify(Object.fromEntries(new FormData(form)))});showError("authError");enterChat(data.username)}catch(e){showError("authError",e.message)}}
$("loginForm").addEventListener("submit",e=>{e.preventDefault();authenticate("/api/login",e.currentTarget)});
$("registerForm").addEventListener("submit",e=>{e.preventDefault();authenticate("/api/register",e.currentTarget)});
function connectSocket(){if(typeof io==="undefined"){showError("chatError","Could not load the Socket.IO client. Restart the server with internet once so it can save it locally.");return}if(socket)socket.disconnect();socket=io({transports:["websocket","polling"],reconnection:true,reconnectionDelay:500});socket.on("connect",()=>{$("connectionBadge").textContent="Connected";$("connectionBadge").classList.add("online");showError("chatError");if(activeConversation){socket.emit("join_conversation",{conversation_id:activeConversation});syncActiveConversation()}refreshSidebar();flushPending()});socket.on("message_ack",d=>{if(d?.stored&&d.message_id)removePending(d.message_id)});socket.on("connect_error",e=>{$("connectionBadge").textContent="Offline";$("connectionBadge").classList.remove("online");showError("chatError","Connection problem: "+(e&&e.message?e.message:e))});socket.on("disconnect",()=>{$("connectionBadge").textContent="Reconnecting…";$("connectionBadge").classList.remove("online")});socket.on("chat_error",d=>{showError("chatError",d.error);failPending(d.message_id)});socket.on("conversations_changed",()=>refreshSidebar());socket.on("new_message",data=>{
    const m=readPayload(data);logRoundTrip(m);
    // Conversation IDs can arrive as different JS value types depending on
    // the source (history/API versus Socket.IO). Compare their string forms.
    const messageConversationId = String(m.conversation_id ?? "");
    const openedConversationId = String(activeConversation ?? "");

    if(openedConversationId && messageConversationId === openedConversationId){
      // Render immediately in the conversation that is already on screen.
      // addMessage also prevents duplicates if the history request is still
      // completing while this live event arrives.
      addMessage(m);
      // A message received while its conversation is open is immediately read.
      markConversationRead(messageConversationId);
    }
    // Always update the outside conversation list and unread badges.
    refreshSidebar();
  })}
async function refreshSidebar(){try{const [conversations,users]=await Promise.all([api("/api/conversations"),api("/api/users")]);$("conversationList").innerHTML="";conversations.conversations.forEach(c=>{
      const b=document.createElement("button");b.className="conversation";
      if(c.conversation_id===activeConversation)b.classList.add("selected");
      const avatar=document.createElement("span");avatar.className="avatar";avatar.textContent=(c.title||"?")[0].toUpperCase();
      const wrap=document.createElement("span");wrap.className="item";
      const title=document.createElement("strong");title.textContent=c.title;
      const preview=document.createElement("small");
      preview.textContent=c.kind==="group"?`Members: ${(c.members||[]).join(", ")}`:(c.last_message||"Direct message");
      wrap.append(title,preview);b.append(avatar,wrap);
      if(c.unread_count>0){const badge=document.createElement("span");badge.className="unread-badge";badge.textContent=c.unread_count>99?"99+":String(c.unread_count);badge.setAttribute("aria-label",`${c.unread_count} unread messages`);b.append(badge)}
      b.onclick=()=>openConversation(c.conversation_id,c.title,c.kind,c.members||[]);
      $("conversationList").append(b)
    });$("userList").innerHTML="";users.users.forEach(username=>{const b=document.createElement("button");b.className="person";const avatar=document.createElement("span");avatar.className="avatar";avatar.textContent=username[0].toUpperCase();const wrap=document.createElement("span");wrap.className="item";const title=document.createElement("strong");title.textContent=username;const sub=document.createElement("small");sub.textContent="Start direct chat";wrap.append(title,sub);b.append(avatar,wrap);b.onclick=async()=>{try{const d=await api("/api/direct",{method:"POST",body:JSON.stringify({username})});await refreshSidebar();openConversation(d.conversation_id,username)}catch(e){showError("chatError",e.message)}};$("userList").append(b)})}catch(e){showError("chatError",e.message)}}
// Re-fetch the open conversation after reconnecting. Socket.IO cannot replay
// events sent while this device was offline, so history must be synchronized.
async function syncActiveConversation(){
  const cid=activeConversation;
  if(!cid)return;
  try{
    const data=await api("/api/history/"+encodeURIComponent(cid));
    // Ignore a late response if the user has opened a different conversation.
    if(String(activeConversation)!==String(cid))return;
    data.messages.forEach(addMessage);
    await markConversationRead(cid);
  }catch(e){showError("chatError",e.message)}
}
async function markConversationRead(cid){
  try{
    await api("/api/read/"+encodeURIComponent(cid),{method:"POST"});
    refreshSidebar();
  }catch(e){showError("chatError",e.message)}
}
async function openConversation(cid,title,kind="direct",members=[]){
  if(activeConversation&&socket?.connected)socket.emit("leave_conversation",{conversation_id:activeConversation});
  activeConversation=cid;
  $("chatTitle").textContent=title;
  $("chatSubtitle").textContent=kind==="group"
    ?`Group members (${members.length}): ${members.join(", ")}`
    :"Messages are saved automatically.";
  $("messages").innerHTML="";
  // Restore locally queued messages immediately, even before the server responds.
  loadPending().filter(m=>String(m.conversation_id)===String(cid)).forEach(addMessage);
  $("messageInput").disabled=false;$("sendBtn").disabled=false;
  if(socket?.connected)socket.emit("join_conversation",{conversation_id:cid});
  try{
    await api("/api/read/"+encodeURIComponent(cid),{method:"POST"});
    const data=await api("/api/history/"+encodeURIComponent(cid));
    data.messages.forEach(addMessage);
    refreshSidebar();
  }catch(e){showError("chatError",e.message)}
}
function addMessage(m){if(document.querySelector(`[data-mid="${esc(m.message_id)}"]`)){if(m.sender?.toLowerCase()===currentUser?.toLowerCase())removePending(m.message_id);return;}const box=document.createElement("div");box.className="bubble"+(m.sender.toLowerCase()===currentUser.toLowerCase()?" mine":"");box.dataset.mid=m.message_id;const body=document.createElement("div");body.textContent=m.body;const meta=document.createElement("div");meta.className="meta";meta.textContent=`${m.sender} · ${new Date(m.timestamp).toLocaleTimeString([],{hour:"2-digit",minute:"2-digit"})}${m.pending?" · Pending":""}`;box.append(body,meta);$("messages").append(box);$("messages").scrollTop=$("messages").scrollHeight}
$("messageForm").addEventListener("submit",e=>{e.preventDefault();showError("chatError");const body=$("messageInput").value.trim();if(!body||!activeConversation)return;const message={message_id:uuid(),sender:currentUser,conversation_id:activeConversation,body,timestamp:new Date().toISOString(),protocol:$("protocolSelect").value,pending:true};const queue=loadPending();queue.push(message);savePending(queue);addMessage(message);$("messageInput").value="";if(socket?.connected){setMessageStatus(message.message_id,"Sending");sentAt.set(message.message_id,performance.now());socket.emit("send_message",makePayload(message))}});
$("logoutBtn").onclick=async()=>{if(socket)socket.disconnect();await api("/api/logout",{method:"POST"});location.reload()};$("refreshBtn").onclick=refreshSidebar;
$("groupBtn").onclick=async()=>{const name=prompt("Group name:");if(!name)return;const members=prompt("Other member usernames, separated by commas:");if(members===null)return;try{const d=await api("/api/groups",{method:"POST",body:JSON.stringify({name,members:members.split(",").map(x=>x.trim()).filter(Boolean)})});await refreshSidebar();const created=(await api("/api/conversations")).conversations.find(c=>c.conversation_id===d.conversation_id);openConversation(d.conversation_id,name,"group",created?.members||[])}catch(e){showError("chatError",e.message)}};
// Live metrics panel, refreshed every second while open.
let metricsTimer=null;
async function showMetrics(){try{const data=await api("/api/metrics");$("metricsPanel").textContent=Object.entries(data).map(([k,v])=>`${k.replaceAll("_"," ")}: ${v}`).join("\n")}catch(e){showError("chatError",e.message)}}
$("metricsBtn").onclick=()=>{const hidden=$("metricsPanel").classList.toggle("hidden");clearInterval(metricsTimer);if(!hidden){showMetrics();metricsTimer=setInterval(showMetrics,1000)}};
(async()=>{try{const data=await api("/api/me");enterChat(data.username)}catch(_){}})();
