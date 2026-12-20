import React, { useEffect, useMemo, useState } from "react";
import {
  Activity, AlertCircle, ArrowDownRight, ArrowUpRight, Banknote, Bell,
  BriefcaseBusiness, Building2, CalendarCheck, CalendarDays, Check,
  CheckCircle2, ChevronDown, CircleDollarSign, Clock3, Command, FileText,
  LayoutDashboard, LogOut, Menu, Plus, Search, ShieldCheck, Users,
  Wallet, X, RefreshCw, UserRound, ClipboardList, Settings, Filter,
  MoreHorizontal, Eye, Pencil, Trash2, CheckCheck, CircleUserRound
} from "lucide-react";
import api, { errorMessage, login } from "./api";

const nav = [
  { id:"dashboard", label:"Overview", icon:LayoutDashboard, group:"WORKSPACE", roles:["admin","hr","employee"] },
  { id:"employees", label:"Employees", icon:Users, group:"PEOPLE", roles:["admin","hr"] },
  { id:"departments", label:"Departments", icon:Building2, group:"PEOPLE", roles:["admin","hr","employee"] },
  { id:"attendance", label:"Attendance", icon:CalendarCheck, group:"PEOPLE", roles:["admin","hr","employee"] },
  { id:"leaves", label:"Leave management", icon:CalendarDays, group:"PEOPLE", roles:["admin","hr","employee"] },
  { id:"projects", label:"Projects", icon:BriefcaseBusiness, group:"OPERATIONS", roles:["admin","hr","employee"] },
  { id:"salary", label:"Salary structures", icon:CircleDollarSign, group:"FINANCE", roles:["admin","hr"] },
  { id:"payroll", label:"Payroll & payslips", icon:Wallet, group:"FINANCE", roles:["admin","hr","employee"] },
  { id:"users", label:"User accounts", icon:ShieldCheck, group:"ADMINISTRATION", roles:["admin","hr"] },
  { id:"audit", label:"Audit trail", icon:ClipboardList, group:"ADMINISTRATION", roles:["admin"] },
];

const titleCase = (s="") => s.replaceAll("_"," ").replace(/\b\w/g, c => c.toUpperCase());
const money = (v) => new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR",maximumFractionDigits:2}).format(Number(v||0));
const dateText = (v) => v ? new Date(v).toLocaleDateString("en-IN",{day:"2-digit",month:"short",year:"numeric"}) : "—";
const shortDate = () => new Date().toISOString().slice(0,10);

function App(){
  const [user,setUser] = useState(()=>{ try{return JSON.parse(localStorage.getItem("ems_user")||"null")}catch{return null} });
  const [page,setPage] = useState("dashboard");
  const [sidebarOpen,setSidebarOpen] = useState(false);
  const [toast,setToast] = useState(null);
  const [refreshKey,setRefreshKey] = useState(0);
  const [busy,setBusy] = useState(false);

  const notify=(message,type="success")=>{setToast({message,type});setTimeout(()=>setToast(null),3800)};
  const signOut=()=>{localStorage.removeItem("ems_token");localStorage.removeItem("ems_user");setUser(null);setPage("dashboard")};

  if(!user) return <Login onLogin={setUser} notify={notify}/>;
  const visibleNav=nav.filter(n=>n.roles.includes(user.role));
  const active=visibleNav.find(n=>n.id===page)||visibleNav[0];
  const refresh=()=>setRefreshKey(x=>x+1);

  return <div className="app-shell">
    <aside className={`sidebar ${sidebarOpen?"sidebar-open":""}`}>
      <div className="brand"><div className="brand-mark"><Command size={19}/></div><div><b>PeopleOS</b><span>PEOPLE OPERATIONS</span></div><button className="icon-btn mobile-close" onClick={()=>setSidebarOpen(false)}><X size={18}/></button></div>
      <div className="workspace-pill"><span className="online-dot"/><span>Workspace</span><ChevronDown size={14}/></div>
      <nav className="side-nav">
        {["WORKSPACE","PEOPLE","OPERATIONS","FINANCE","ADMINISTRATION"].map(group=>{
          const items=visibleNav.filter(n=>n.group===group); if(!items.length)return null;
          return <div className="nav-group" key={group}><div className="nav-caption">{group}</div>{items.map(item=><button key={item.id} className={`nav-item ${page===item.id?"active":""}`} onClick={()=>{setPage(item.id);setSidebarOpen(false)}}><item.icon size={17}/><span>{item.label}</span>{item.id==="leaves"&&user.role!=="employee"?<span className="nav-pip"/>:null}</button>)}</div>
        })}
      </nav>
      <div className="sidebar-bottom"><div className="help-card"><div className="help-icon"><ShieldCheck size={17}/></div><b>People first.</b><p>Your team's workspace for a smoother workday.</p></div><div className="profile-mini"><div className="avatar">{(user.username||"U").slice(0,1).toUpperCase()}</div><div className="profile-meta"><b>{user.username}</b><span>{titleCase(user.role)}</span></div><button className="icon-btn" onClick={signOut} title="Sign out"><LogOut size={17}/></button></div></div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div className="top-left"><button className="icon-btn mobile-menu" onClick={()=>setSidebarOpen(true)}><Menu size={20}/></button><div className="crumb">Workspace <span>/</span> <b>{active?.label||"Overview"}</b></div></div><div className="top-actions"><div className="today-chip"><CalendarDays size={15}/>{new Date().toLocaleDateString("en-IN",{weekday:"short",day:"numeric",month:"short"})}</div><button className="icon-btn notification-btn" title="Notifications"><Bell size={18}/><i/></button><div className="top-user"><div className="avatar avatar-sm">{(user.username||"U").slice(0,1).toUpperCase()}</div><span>{user.username}</span></div></div></header>
      <div className="page-wrap">
        <div className="page-heading"><div><div className="eyebrow">PEOPLE OPERATIONS / {active?.group||"WORKSPACE"}</div><h1>{active?.label||"Overview"}</h1><p>{pageSubtitle(page,user.role)}</p></div><div className="heading-actions"><button className="btn btn-ghost" onClick={refresh}><RefreshCw size={15}/> Refresh</button></div></div>
        <PageContent page={page} user={user} refreshKey={refreshKey} notify={notify} busy={busy} setBusy={setBusy}/>
      </div>
    </main>
    {toast&&<div className={`toast ${toast.type}`}><span>{toast.type==="success"?<CheckCircle2 size={18}/>:<AlertCircle size={18}/>}</span>{toast.message}<button onClick={()=>setToast(null)}><X size={15}/></button></div>}
  </div>
}

function pageSubtitle(page,role){
 const map={dashboard:role==="employee"?"Your personal workday at a glance.":"A live pulse of your organization.",employees:"Manage employee records, teams and work profiles.",departments:"Organize people into clear teams and functions.",attendance:"Track daily attendance and review monthly records.",leaves:"Review requests and keep time-off moving.",projects:"Coordinate projects, owners and team assignments.",salary:"Maintain salary structures and compensation history.",payroll:"Generate payroll, approve payments and view payslips.",users:"Manage secure access to the workspace.",audit:"A chronological record of important workspace activity."}; return map[page]||"Manage your workspace.";
}

function Login({onLogin,notify}){
 const [username,setUsername]=useState("");const [password,setPassword]=useState("");const [loading,setLoading]=useState(false);const [error,setError]=useState("");
 const submit=async(e)=>{e.preventDefault();setLoading(true);setError("");try{const profile=await login(username,password);onLogin(profile)}catch(err){setError(errorMessage(err))}finally{setLoading(false)}};
 return <div className="login-screen"><div className="login-art"><div className="art-grid"/><div className="art-content"><div className="brand brand-light"><div className="brand-mark"><Command size={19}/></div><div><b>PeopleOS</b><span>PEOPLE OPERATIONS</span></div></div><div className="art-copy"><div className="eyebrow light">THE WORKPLACE, IN SYNC</div><h1>Good work<br/><em>starts with</em><br/>good people.</h1><p>A connected space to bring your people, projects and progress together.</p></div><div className="art-foot"><span>EMPLOYEE MANAGEMENT SYSTEM</span><span>BUILT FOR BETTER WORK</span></div></div></div><div className="login-panel"><form className="login-form" onSubmit={submit}><div className="login-mobile-brand"><div className="brand-mark"><Command size={19}/></div><b>PeopleOS</b></div><div className="eyebrow">WELCOME BACK</div><h2>Sign in to your workspace</h2><p className="muted">Enter your account details to continue.</p>{error&&<div className="inline-error"><AlertCircle size={16}/>{error}</div>}<label>Username<input autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} placeholder="Your username" required/></label><label>Password<input type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="Enter your password" required/></label><button className="btn btn-primary btn-full" disabled={loading}>{loading?"Signing in…":"Sign in"} <span>→</span></button><div className="login-note"><ShieldCheck size={15}/> Secure access powered by your organization</div></form><div className="login-footer">© {new Date().getFullYear()} PeopleOS · Employee Management System</div></div></div>
}

function PageContent({page,user,refreshKey,notify}){
 if(page==="dashboard") return <Dashboard user={user} refreshKey={refreshKey}/>;
 if(page==="employees") return <Employees user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="departments") return <Departments user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="attendance") return <Attendance user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="leaves") return <Leaves user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="projects") return <Projects user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="salary") return <Salary refreshKey={refreshKey} notify={notify}/>;
 if(page==="payroll") return <Payroll user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="users") return <UsersPage user={user} refreshKey={refreshKey} notify={notify}/>;
 if(page==="audit") return <Audit refreshKey={refreshKey}/>;
 return <EmptyState/>;
}

function useResource(path,refreshKey=0,params={}){
 const [data,setData]=useState([]),[loading,setLoading]=useState(true),[error,setError]=useState("");
 const paramKey=JSON.stringify(params);
 useEffect(()=>{let alive=true;const load=()=>{setLoading(true);api.get(path,{params}).then(r=>{if(alive){setData(r.data);setError("")}}).catch(e=>{if(alive){setError(errorMessage(e));setData([])}}).finally(()=>alive&&setLoading(false))};load();window.addEventListener("ems:refresh",load);return()=>{alive=false;window.removeEventListener("ems:refresh",load)}},[path,refreshKey,paramKey]);
 return {data,setData,loading,error,reload:()=>api.get(path,{params}).then(r=>setData(r.data))};
}

function Dashboard({user,refreshKey}){
 const admin=user.role!=="employee";const {data,loading,error}=useResource(admin?"/dashboard/admin":"/dashboard/me",refreshKey);
 if(loading)return <Loading/>;
 if(error)return <ErrorPanel message={error}/>;
 if(!admin)return <EmployeeHome data={data}/>;
 const cards=[
  ["Total employees",data.total_employees,Users,"#eaf1ff","blue"],
  ["Active employees",data.active_employees,CheckCircle2,"#e8f7f0","green"],
  ["Departments",data.total_departments,Building2,"#f2edff","purple"],
  ["Active projects",data.active_projects,BriefcaseBusiness,"#fff2e6","orange"],
  ["Present today",data.present_today,CalendarCheck,"#e8f7f0","green"],
  ["Pending leaves",data.pending_leaves,Clock3,"#fff5df","amber"],
 ];
 return <div className="stack-lg"><div className="welcome-banner"><div><div className="eyebrow light">ORGANIZATION SNAPSHOT</div><h2>Good {new Date().getHours()<12?"morning":new Date().getHours()<17?"afternoon":"evening"}, {user.username}.</h2><p>Here's what's happening across your organization today.</p></div><div className="banner-orb"><Users size={44}/></div></div><div className="stats-grid">{cards.map(([label,value,Icon,bg,color])=><div className="stat-card" key={label}><div className={`stat-icon ${color}`} style={{background:bg}}><Icon size={18}/></div><div className="stat-label">{label}</div><div className="stat-value">{value??0}</div><div className="stat-foot"><span className="tiny-dot"/> Live workspace data</div></div>)}</div><div className="dashboard-grid"><section className="panel"><PanelTitle title="Department distribution" subtitle="People across your organization"/><div className="department-bars">{(data.department_distribution||[]).length?(data.department_distribution||[]).map(d=><div className="bar-row" key={d.department_id}><div className="bar-label"><span>{d.department_name}</span><b>{d.employee_count}</b></div><div className="bar-track"><div className="bar-fill" style={{width:`${Math.max(3,(d.employee_count/Math.max(1,data.total_employees))*100)}%`}}/></div></div>):<EmptyInline text="No departments yet."/>}</div></section><section className="panel"><PanelTitle title="Payroll overview" subtitle="Current month snapshot"/><div className="payroll-total"><span>Total net payroll</span><b>{money(data.payroll?.total_net_salary)}</b></div><div className="payroll-breakdown"><div><span className="status-dot draft"/>Draft <b>{data.payroll?.draft_count||0}</b></div><div><span className="status-dot approved"/>Approved <b>{data.payroll?.approved_count||0}</b></div><div><span className="status-dot paid"/>Paid <b>{data.payroll?.paid_count||0}</b></div></div><div className="subtle-line"/><div className="mini-metric"><span>Gross salary</span><b>{money(data.payroll?.total_gross_salary)}</b></div><div className="mini-metric"><span>Total deductions</span><b>{money(data.payroll?.total_deductions)}</b></div></section></div></div>
}
function EmployeeHome({data}){return <div className="stack-lg"><div className="welcome-banner"><div><div className="eyebrow light">YOUR WORKSPACE</div><h2>Welcome, {data.employee_name}.</h2><p>Your workday, attendance and team activity in one place.</p></div><div className="banner-orb"><UserRound size={44}/></div></div><div className="stats-grid">{[["Present days",data.attendance_present],["Absent days",data.attendance_absent],["Incomplete days",data.attendance_incomplete],["Pending leaves",data.pending_leaves],["Assigned projects",data.assigned_projects],["Active projects",data.active_projects]].map(([l,v])=><div className="stat-card" key={l}><div className="stat-label">{l}</div><div className="stat-value">{v??0}</div><div className="stat-foot">Current month / account total</div></div>)}</div><div className="dashboard-grid"><section className="panel"><PanelTitle title="Leave overview" subtitle="Your requests at a glance"/><div className="leave-summary"><div><b>{data.pending_leaves}</b><span>Pending</span></div><div><b>{data.approved_leaves}</b><span>Approved</span></div><div><b>{data.rejected_leaves}</b><span>Rejected</span></div></div></section><section className="panel"><PanelTitle title="Latest payslip" subtitle="Most recent approved payroll"/><div className="payroll-total"><span>Net salary</span><b>{data.latest_payroll_net_salary==null?"Not available":money(data.latest_payroll_net_salary)}</b></div><StatusPill value={data.latest_payroll_status||"No payslip"}/></section></div></div>}
function PanelTitle({title,subtitle,action}){return <div className="panel-title"><div><h3>{title}</h3>{subtitle&&<p>{subtitle}</p>}</div>{action}</div>}
function Loading(){return <div className="loading-box"><div className="spinner"/><span>Loading workspace data…</span></div>}
function ErrorPanel({message}){return <div className="error-panel"><AlertCircle size={19}/><div><b>Unable to load this section</b><p>{message}</p><small>Check that the FastAPI server is running and the API URL is configured.</small></div></div>}
function EmptyInline({text}){return <div className="empty-inline">{text}</div>}
function EmptyState(){return <div className="panel empty-state"><ClipboardList size={32}/><h3>Nothing to show yet</h3><p>There is no data available for this section.</p></div>}
function StatusPill({value}){let v=String(value||"unknown").toLowerCase();return <span className={`status-pill ${v.replaceAll(" ","-")}`}>{titleCase(v)}</span>}

function DataTable({columns,rows,loading,error,empty="No records found.",rowKey="id",actions}){if(loading)return <Loading/>;if(error)return <ErrorPanel message={error}/>;return <div className="table-wrap"><table><thead><tr>{columns.map(c=><th key={c.key}>{c.label}</th>)}{actions&&<th className="right">Actions</th>}</tr></thead><tbody>{rows.length?rows.map((r,i)=><tr key={r[rowKey]??i}>{columns.map(c=><td key={c.key}>{c.render?c.render(r):r[c.key]??"—"}</td>)}{actions&&<td className="right"><div className="row-actions">{actions(r)}</div></td>}</tr>):<tr><td colSpan={columns.length+(actions?1:0)}><div className="table-empty"><ClipboardList size={23}/><b>{empty}</b><span>New records will appear here.</span></div></td></tr>}</tbody></table></div>}
function SectionPanel({children}){return <section className="panel section-panel">{children}</section>}
function Toolbar({children}){return <div className="toolbar">{children}</div>}
function SearchBox({value,onChange,placeholder="Search records..."}){return <div className="search-box"><Search size={16}/><input value={value} onChange={e=>onChange(e.target.value)} placeholder={placeholder}/></div>}
function Modal({title,onClose,children,wide=false}){return <div className="modal-backdrop" onMouseDown={e=>e.target===e.currentTarget&&onClose()}><div className={`modal ${wide?"modal-wide":""}`}><div className="modal-head"><div><div className="eyebrow">WORKSPACE ACTION</div><h3>{title}</h3></div><button className="icon-btn" onClick={onClose}><X size={18}/></button></div>{children}</div></div>}
function Field({label,name,value,onChange,type="text",required=false,placeholder="",options,step}){return <label className="field">{label}{options?<select name={name} value={value??""} onChange={e=>onChange(name,e.target.value)} required={required}><option value="">Select {label.toLowerCase()}</option>{options.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select>:<input name={name} type={type} value={value??""} onChange={e=>onChange(name,e.target.value)} required={required} placeholder={placeholder} step={step}/>}</label>}
function FormModal({title,fields,initial={},onClose,onSubmit,submitLabel="Save"}){const [values,setValues]=useState(()=>({...Object.fromEntries(fields.map(f=>[f.name,f.default??""])),...initial}));const [saving,setSaving]=useState(false);const [error,setError]=useState("");const change=(n,v)=>setValues(p=>({...p,[n]:v}));const submit=async e=>{e.preventDefault();setSaving(true);setError("");try{await onSubmit(values);window.dispatchEvent(new Event("ems:refresh"));onClose()}catch(err){setError(errorMessage(err))}finally{setSaving(false)}};return <Modal title={title} onClose={onClose}><form className="form-grid" onSubmit={submit}>{fields.map(f=><Field key={f.name} {...f} value={values[f.name]??f.default??""} onChange={change}/>)}{error&&<div className="inline-error span-2"><AlertCircle size={15}/>{error}</div>}<div className="form-actions span-2"><button type="button" className="btn btn-ghost" onClick={onClose}>Cancel</button><button className="btn btn-primary" disabled={saving}>{saving?"Saving…":submitLabel}</button></div></form></Modal>}
function useToastAction(notify){return async(fn,msg)=>{try{await fn();window.dispatchEvent(new Event("ems:refresh"));notify(msg);return true}catch(e){notify(errorMessage(e),"error");return false}}}


function Employees({ user, refreshKey, notify }) {
  const r = useResource("/employees/", refreshKey, {
    skip: 0,
    limit: 100
  });

  const d = useResource("/departments/", refreshKey);

  const [search, setSearch] = useState("");
  const [modal, setModal] = useState(false);
  const [edit, setEdit] = useState(null);

  const action = useToastAction(notify);

  const rows = r.data.filter(x =>
    `${x.first_name} ${x.last_name} ${x.email}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  const fields = [
    {
      name: "first_name",
      label: "First name",
      required: true
    },
    {
      name: "last_name",
      label: "Last name",
      required: true
    },
    {
      name: "email",
      label: "Email",
      type: "email",
      required: true
    },
    {
      name: "phone",
      label: "Phone"
    },
    {
      name: "salary",
      label: "Monthly salary",
      type: "number",
      step: "0.01",
      required: true
    },
    {
      name: "department_id",
      label: "Department",
      type: "text",
      options: d.data.map(x => ({
        value: x.id,
        label: x.name
      }))
    }
  ];

  const employeePayload = v => ({
    ...v,
    salary: Number(v.salary),
    department_id: v.department_id
      ? Number(v.department_id)
      : null
  });

  const editEmployee = async v => {
    await api.put(
      `/employees/${edit.id}`,
      employeePayload(v)
    );
    window.location.reload();
  };

  const createEmployee = async v => {
    await api.post(
      "/employees/",
      employeePayload(v)
    );
    window.location.reload();
  };

  
const deleteEmployee = async (employee) => {
  const confirmed = window.confirm(
    `Permanently delete ${employee.first_name} ${employee.last_name}?`
  );

  if (!confirmed) return;

  try {
    const response = await api.delete(
      `/employees/${employee.id}`
    );

    notify(
      response.data?.message || "Employee deleted successfully",
      "success"
    );

    window.location.reload();

  } catch (error) {
    console.error("Employee deletion failed:", error);

    notify(errorMessage(error), "error");
  }
};


  const deactivateEmployee = async employee => {
    const confirmed = window.confirm(
      `Deactivate ${employee.first_name} ${employee.last_name}?`
    );

    if (!confirmed) return;

    await action(
      () => api.patch(
        `/employees/${employee.id}/deactivate`
      ),
      "Employee deactivated"
    );

    window.location.reload();
  };

  return (
    <div className="stack-lg">
      <Toolbar>
        <SearchBox
          value={search}
          onChange={setSearch}
          placeholder="Search name or email…"
        />

        <div className="toolbar-spacer" />

        <span className="result-count">
          {rows.length} employees
        </span>

        <button
          className="btn btn-primary"
          onClick={() => {
            setEdit(null);
            setModal(true);
          }}
        >
          <Plus size={16} /> Add employee
        </button>
      </Toolbar>

      <SectionPanel>
        <PanelTitle
          title="Employee directory"
          subtitle="Employee records and department assignments"
        />

        <DataTable
          loading={r.loading}
          error={r.error}
          rows={rows}
          columns={[
            {
              key: "id",
              label: "ID"
            },
            {
              key: "name",
              label: "Employee",
              render: x => (
                <div className="person-cell">
                  <div className="avatar avatar-table">
                    {x.first_name?.[0]}
                    {x.last_name?.[0]}
                  </div>
                  <div>
                    <b>{x.first_name} {x.last_name}</b>
                    <span>{x.email}</span>
                  </div>
                </div>
              )
            },
            {
              key: "phone",
              label: "Phone"
            },
            {
              key: "department_id",
              label: "Department",
              render: x =>
                d.data.find(y => y.id === x.department_id)?.name
                || "Unassigned"
            },
            {
              key: "salary",
              label: "Salary",
              render: x => money(x.salary)
            },
            {
              key: "is_active",
              label: "Status",
              render: x => (
                <StatusPill
                  value={x.is_active ? "Active" : "Inactive"}
                />
              )
            }
          ]}
          actions={x => (
            <>
              <button
                className="icon-btn"
                title="Edit employee"
                onClick={() => {
                  setEdit(x);
                  setModal(true);
                }}
              >
                <Pencil size={15} />
              </button>

              {user.role === "admin" && (
                <>
                  {x.is_active && (
                    <button
                      className="icon-btn"
                      title="Deactivate employee"
                      onClick={() => deactivateEmployee(x)}
                    >
                      <X size={15} />
                    </button>
                  )}

                  <button
                    className="icon-btn danger-icon"
                    title="Permanently delete employee"
                    onClick={() => deleteEmployee(x)}
                  >
                    <Trash2 size={15} />
                  </button>
                </>
              )}
            </>
          )}
        />
      </SectionPanel>

      {modal && (
        <FormModal
          title={edit ? "Update employee" : "Add employee"}
          fields={fields}
          initial={
            edit
              ? {
                  ...edit,
                  department_id: edit.department_id ?? ""
                }
              : { salary: "30000" }
          }
          onClose={() => setModal(false)}
          onSubmit={edit ? editEmployee : createEmployee}
        />
      )}
    </div>
  );
}
function Departments({user,refreshKey,notify}){const r=useResource("/departments/",refreshKey);const [modal,setModal]=useState(false),[edit,setEdit]=useState(null);const action=useToastAction(notify);const canManage=user.role!=="employee";const canDelete=user.role==="admin";return <div className="stack-lg"><Toolbar><span className="result-count">{r.data.length} departments</span><div className="toolbar-spacer"/>{canManage&&<button className="btn btn-primary" onClick={()=>{setEdit(null);setModal(true)}}><Plus size={16}/> New department</button>}</Toolbar><SectionPanel><PanelTitle title="Departments" subtitle="Organization structure and team descriptions"/><DataTable loading={r.loading} error={r.error} rows={r.data} columns={[{key:"id",label:"ID"},{key:"name",label:"Department"},{key:"description",label:"Description"}]} actions={canManage?x=><><button className="icon-btn" onClick={()=>{setEdit(x);setModal(true)}}><Pencil size={15}/></button>{canDelete&&<button className="icon-btn danger-icon" onClick={()=>action(()=>api.delete(`/departments/${x.id}`),"Department deleted")}><Trash2 size={15}/></button>}</>:null}/></SectionPanel>{modal&&<FormModal title={edit?"Edit department":"Create department"} fields={[{name:"name",label:"Department name",required:true},{name:"description",label:"Description"}]} initial={edit||{}} onClose={()=>setModal(false)} onSubmit={v=>edit?api.patch(`/departments/${edit.id}`,v):api.post("/departments/",v)}/>}</div>}

function Attendance({ user, refreshKey, notify }) {
  const emp = user.role === "employee";

  const r = useResource(
    emp ? "/attendance/me" : "/attendance/",
    refreshKey,
    { skip: 0, limit: 100 }
  );

  const employees = useResource(
    "/employees/",
    refreshKey,
    { skip: 0, limit: 100 }
  );

  const [month, setMonth] = useState(new Date().getMonth() + 1);
  const [year, setYear] = useState(new Date().getFullYear());
  const [review, setReview] = useState([]);
  const [busy, setBusy] = useState(false);

  const [reportDate, setReportDate] = useState(
    new Date().toISOString().slice(0, 10)
  );
  const [report, setReport] = useState([]);

  const [absentEmployee, setAbsentEmployee] = useState("");
  const [absentDate, setAbsentDate] = useState("");

  const [correction, setCorrection] = useState({
    employee_id: "",
    attendance_date: "",
    check_in: "",
    check_out: ""
  });

  const action = useToastAction(notify);

  const refresh = () => {
    // Refresh resource-backed attendance data.
    window.location.reload();
  };

  const getReview = async () => {
    setBusy(true);
    try {
      const response = await api.get("/attendance/monthly-review", {
        params: {
          period_month: month,
          period_year: year
        }
      });
      setReview(response.data);
    } catch (e) {
      notify(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  };

  const getReport = async () => {
    setBusy(true);
    try {
      const response = await api.get("/attendance/report", {
        params: { attendance_date: reportDate }
      });
      setReport(response.data);
    } catch (e) {
      notify(errorMessage(e), "error");
    } finally {
      setBusy(false);
    }
  };

  const markAbsent = async (e) => {
    e.preventDefault();

    await action(
      () => api.post("/attendance/mark-absent", null, {
        params: {
          employee_id: Number(absentEmployee),
          attendance_date: absentDate
        }
      }),
      "Employee marked absent"
    );

    setAbsentEmployee("");
    setAbsentDate("");
    refresh();
  };

  const correctAttendance = async (e) => {
    e.preventDefault();

    await action(
      () => api.post("/attendance/correct", {
        employee_id: Number(correction.employee_id),
        attendance_date: correction.attendance_date,
        check_in: new Date(correction.check_in).toISOString(),
        check_out: new Date(correction.check_out).toISOString()
      }),
      "Attendance corrected"
    );

    setCorrection({
      employee_id: "",
      attendance_date: "",
      check_in: "",
      check_out: ""
    });

    refresh();
  };

  const verifyMonth = async (employeeId) => {
    await action(
      () => api.post("/attendance/verify-month", {
        employee_id: employeeId,
        period_month: month,
        period_year: year,
        notes: "Reviewed in PeopleOS"
      }),
      "Monthly attendance verified"
    );

    getReview();
  };

  const employeeOptions = employees.data || [];

  return (
    <div className="stack-lg">

      <div className="action-strip">
        {emp && (
          <>
            <button
              onClick={() => action(
                () => api.post("/attendance/check-in"),
                "Checked in successfully"
              )}
            >
              Check In
            </button>

            <button
              onClick={() => action(
                () => api.post("/attendance/check-out"),
                "Checked out successfully"
              )}
            >
              Check Out
            </button>
          </>
        )}
      </div>

      {!emp && (
        <>
          <SectionPanel title="Mark Employee Absent">
            <form onSubmit={markAbsent} className="form-grid">
              <Field label="Employee">
                <select
                  required
                  value={absentEmployee}
                  onChange={(e) => setAbsentEmployee(e.target.value)}
                >
                  <option value="">Select employee</option>
                  {employeeOptions.map((employee) => (
                    <option key={employee.id} value={employee.id}>
                      {employee.first_name} {employee.last_name}
                    </option>
                  ))}
                </select>
              </Field>

              <Field label="Attendance Date">
                <input
                  type="date"
                  required
                  value={absentDate}
                  onChange={(e) => setAbsentDate(e.target.value)}
                />
              </Field>

              <button type="submit">Mark Absent</button>
            </form>
          </SectionPanel>

          <SectionPanel title="Correct Attendance">
            <form onSubmit={correctAttendance} className="form-grid">
              <Field label="Employee">
                <select
                  required
                  value={correction.employee_id}
                  onChange={(e) => setCorrection({
                    ...correction,
                    employee_id: e.target.value
                  })}
                >
                  <option value="">Select employee</option>
                  {employeeOptions.map((employee) => (
                    <option key={employee.id} value={employee.id}>
                      {employee.first_name} {employee.last_name}
                    </option>
                  ))}
                </select>
              </Field>

              <Field label="Attendance Date">
                <input
                  type="date"
                  required
                  value={correction.attendance_date}
                  onChange={(e) => setCorrection({
                    ...correction,
                    attendance_date: e.target.value
                  })}
                />
              </Field>

              <Field label="Check In">
                <input
                  type="datetime-local"
                  required
                  value={correction.check_in}
                  onChange={(e) => setCorrection({
                    ...correction,
                    check_in: e.target.value
                  })}
                />
              </Field>

              <Field label="Check Out">
                <input
                  type="datetime-local"
                  required
                  value={correction.check_out}
                  onChange={(e) => setCorrection({
                    ...correction,
                    check_out: e.target.value
                  })}
                />
              </Field>

              <button type="submit">Correct Attendance</button>
            </form>
          </SectionPanel>

          <SectionPanel title="Daily Attendance Report">
            <div className="action-strip">
              <input
                type="date"
                value={reportDate}
                onChange={(e) => setReportDate(e.target.value)}
              />
              <button onClick={getReport}>Generate Report</button>
            </div>

            <DataTable
              columns={[
                { key: "employee_name", label: "Employee" },
                { key: "attendance_date", label: "Date" },
                { key: "check_in", label: "Check In" },
                { key: "check_out", label: "Check Out" },
                { key: "working_hours", label: "Working Hours" },
                { key: "status", label: "Status" }
              ]}
              data={report}
            />
          </SectionPanel>

          <SectionPanel title="Monthly Attendance Review">
            <div className="action-strip">
              <input
                type="number"
                min="1"
                max="12"
                value={month}
                onChange={(e) => setMonth(Number(e.target.value))}
              />

              <input
                type="number"
                min="2000"
                max="2100"
                value={year}
                onChange={(e) => setYear(Number(e.target.value))}
              />

              <button onClick={getReview} disabled={busy}>
                {busy ? "Loading..." : "Load Review"}
              </button>
            </div>

            <DataTable
              columns={[
                { key: "employee_name", label: "Employee" },
                { key: "working_days", label: "Working Days" },
                { key: "present_days", label: "Present" },
                { key: "absent_days", label: "Absent" },
                { key: "incomplete_days", label: "Incomplete" },
                { key: "unrecorded_days", label: "Unrecorded" },
                {
                  key: "ready_for_verification",
                  label: "Ready",
                  render: (row) => row.ready_for_verification ? "Yes" : "No"
                },
                {
                  key: "actions",
                  label: "Actions",
                  render: (row) => (
                    <button
                      disabled={!row.ready_for_verification}
                      onClick={() => verifyMonth(row.employee_id)}
                    >
                      Verify
                    </button>
                  )
                }
              ]}
              data={review}
            />
          </SectionPanel>
        </>
      )}

      <SectionPanel title="Attendance Records">
        <DataTable
          columns={[
            { key: "employee_id", label: "Employee ID" },
            { key: "attendance_date", label: "Date" },
            { key: "check_in", label: "Check In" },
            { key: "check_out", label: "Check Out" },
            { key: "working_hours", label: "Working Hours" },
            { key: "status", label: "Status" }
          ]}
          data={r.data || []}
        />
      </SectionPanel>

    </div>
  );
}
function Leaves({user,refreshKey,notify}){const emp=user.role==="employee";const r=useResource(emp?"/leaves/me":"/leaves/",refreshKey,{skip:0,limit:100});const [modal,setModal]=useState(false);const action=useToastAction(notify);return <div className="stack-lg"><Toolbar><span className="result-count">{r.data.length} leave requests</span><div className="toolbar-spacer"/>{emp&&<button className="btn btn-primary" onClick={()=>setModal(true)}><Plus size={16}/> Apply for leave</button>}</Toolbar><SectionPanel><PanelTitle title={emp?"My leave requests":"Leave requests"} subtitle={emp?"Track your submitted time-off requests.":"Review employee leave requests and payment classification."}/><DataTable loading={r.loading} error={r.error} rows={r.data} columns={[{key:"id",label:"ID"},{key:"employee_id",label:"Employee"},{key:"leave_type",label:"Type",render:x=>titleCase(x.leave_type)},{key:"start_date",label:"From",render:x=>dateText(x.start_date)},{key:"end_date",label:"To",render:x=>dateText(x.end_date)},{key:"reason",label:"Reason"},{key:"status",label:"Status",render:x=><StatusPill value={x.status}/>},{key:"is_paid",label:"Paid",render:x=>x.is_paid==null?"—":x.is_paid?"Yes":"No"}]} actions={x=>emp?(x.status==="pending"?<button className="icon-btn danger-icon" title="Cancel request" onClick={()=>action(()=>api.delete(`/leaves/${x.id}/cancel`),"Leave request cancelled")}><X size={15}/></button>:null):x.status==="pending"?<><button className="btn btn-xs btn-success" onClick={()=>action(()=>api.patch(`/leaves/${x.id}/review`,{status:"approved",is_paid:true}),"Leave approved as paid")}><Check size={14}/> Paid</button><button className="btn btn-xs btn-danger" onClick={()=>action(()=>api.patch(`/leaves/${x.id}/review`,{status:"rejected"}),"Leave rejected")}><X size={14}/> Reject</button></>:null}/></SectionPanel>{modal&&<FormModal title="Apply for leave" fields={[{name:"leave_type",label:"Leave type",options:["casual","sick","earned"].map(x=>({value:x,label:titleCase(x)})),required:true},{name:"start_date",label:"Start date",type:"date",required:true,default:shortDate()},{name:"end_date",label:"End date",type:"date",required:true,default:shortDate()},{name:"reason",label:"Reason",required:true}]} onClose={()=>setModal(false)} onSubmit={v=>api.post("/leaves/",v)}/>}</div>}
function Projects({user,refreshKey,notify}){const r=useResource("/projects/",refreshKey,{skip:0,limit:100});const admin=user.role!=="employee";const employees=useResource(admin?"/employees/":"/departments/",refreshKey,{skip:0,limit:100});const [modal,setModal]=useState(false),[assign,setAssign]=useState(null);const action=useToastAction(notify);return <div className="stack-lg"><Toolbar><span className="result-count">{r.data.length} projects</span><div className="toolbar-spacer"/>{admin&&<button className="btn btn-primary" onClick={()=>setModal(true)}><Plus size={16}/> Create project</button>}</Toolbar><div className="project-grid">{r.loading?<Loading/>:r.error?<ErrorPanel message={r.error}/>:r.data.length?r.data.map(p=><div className="project-card" key={p.id}><div className="project-top"><div className="project-symbol"><BriefcaseBusiness size={19}/></div><StatusPill value={p.status}/></div><h3>{p.name}</h3><p>{p.description||"No project description provided."}</p><div className="project-dates"><span><CalendarDays size={14}/> {dateText(p.start_date)}</span><span>{p.end_date?`Ends ${dateText(p.end_date)}`:"Ongoing"}</span></div><div className="project-footer"><span>Project #{p.id}</span>{admin&&<div className="row-actions"><button className="icon-btn" title="Assign employee" onClick={()=>setAssign(p)}><Users size={15}/></button>{user.role==="admin"&&<button className="icon-btn danger-icon" title="Delete project" onClick={()=>action(()=>api.delete(`/projects/${p.id}`),"Project deleted")}><Trash2 size={15}/></button>}</div>}</div></div>):<EmptyState/>}</div>{modal&&<FormModal title="Create project" fields={[{name:"name",label:"Project name",required:true},{name:"description",label:"Description"},{name:"start_date",label:"Start date",type:"date",required:true,default:shortDate()},{name:"end_date",label:"End date",type:"date"},{name:"manager_id",label:"Project manager ID",type:"number"}]} onClose={()=>setModal(false)} onSubmit={v=>api.post("/projects/",{...v,manager_id:v.manager_id?Number(v.manager_id):null})}/>}{assign&&<FormModal title={`Assign to ${assign.name}`} fields={[{name:"employee_id",label:"Employee",options:employees.data.map(e=>({value:e.id,label:`${e.first_name} ${e.last_name} (#${e.id})`})),required:true},{name:"role",label:"Project role",default:"member",required:true}]} onClose={()=>setAssign(null)} onSubmit={v=>api.post(`/projects/${assign.id}/assignments`,{employee_id:Number(v.employee_id),role:v.role})}/>}</div>}
function Salary({refreshKey,notify}){const r=useResource("/salary/",refreshKey,{skip:0,limit:100});const employees=useResource("/employees/",refreshKey,{skip:0,limit:100});const [modal,setModal]=useState(false);return <div className="stack-lg"><Toolbar><span className="result-count">{r.data.length} active salary records</span><div className="toolbar-spacer"/><button className="btn btn-primary" onClick={()=>setModal(true)}><Plus size={16}/> Add salary structure</button></Toolbar><SectionPanel><PanelTitle title="Salary structures" subtitle="Compensation components and effective dates"/><DataTable loading={r.loading} error={r.error} rows={r.data} columns={[{key:"employee_id",label:"Employee ID"},{key:"employee",label:"Employee",render:x=>{const e=employees.data.find(y=>y.id===x.employee_id);return e?`${e.first_name} ${e.last_name}`:`Employee #${x.employee_id}`}},{key:"basic_salary",label:"Basic",render:x=>money(x.basic_salary)},{key:"house_allowance",label:"House",render:x=>money(x.house_allowance)},{key:"transport_allowance",label:"Transport",render:x=>money(x.transport_allowance)},{key:"other_allowances",label:"Other",render:x=>money(x.other_allowances)},{key:"fixed_deductions",label:"Fixed deductions",render:x=>money(x.fixed_deductions)},{key:"effective_from",label:"Effective from",render:x=>dateText(x.effective_from)}]}/></SectionPanel>{modal&&<FormModal title="Create salary structure" fields={[{name:"employee_id",label:"Employee",options:employees.data.map(e=>({value:e.id,label:`${e.first_name} ${e.last_name} (#${e.id})`})),required:true},{name:"basic_salary",label:"Basic salary",type:"number",step:"0.01",required:true},{name:"house_allowance",label:"House allowance",type:"number",step:"0.01",default:"0"},{name:"transport_allowance",label:"Transport allowance",type:"number",step:"0.01",default:"0"},{name:"other_allowances",label:"Other allowances",type:"number",step:"0.01",default:"0"},{name:"fixed_deductions",label:"Fixed deductions",type:"number",step:"0.01",default:"0"},{name:"effective_from",label:"Effective from",type:"date",required:true,default:shortDate()}]} onClose={()=>setModal(false)} onSubmit={v=>api.post("/salary/",{...v,employee_id:Number(v.employee_id),basic_salary:Number(v.basic_salary),house_allowance:Number(v.house_allowance||0),transport_allowance:Number(v.transport_allowance||0),other_allowances:Number(v.other_allowances||0),fixed_deductions:Number(v.fixed_deductions||0)})}/>}</div>}
function Payroll({user,refreshKey,notify}){const emp=user.role==="employee";const r=useResource(emp?"/payroll/me":"/payroll/",refreshKey,{skip:0,limit:100});const [modal,setModal]=useState(false);const lastClosedMonth=new Date();lastClosedMonth.setDate(1);lastClosedMonth.setMonth(lastClosedMonth.getMonth()-1);const [month,setMonth]=useState(lastClosedMonth.getMonth()+1),[year,setYear]=useState(lastClosedMonth.getFullYear());const action=useToastAction(notify);return <div className="stack-lg">{!emp&&<Toolbar><span className="result-count">{r.data.length} payroll records</span><div className="toolbar-spacer"/><button className="btn btn-primary" onClick={()=>setModal(true)}><Plus size={16}/> Generate payroll</button></Toolbar>}<SectionPanel><PanelTitle title={emp?"My payslips":"Payroll register"} subtitle={emp?"Only approved and paid payslips are visible.":"Review payroll calculations and processing status."}/><DataTable loading={r.loading} error={r.error} rows={r.data} columns={[{key:"id",label:"Payroll ID"},{key:"employee_id",label:"Employee ID"},{key:"period",label:"Period",render:x=>`${String(x.period_month).padStart(2,"0")}/${x.period_year}`},{key:"working_days",label:"Working days"},{key:"payable_days",label:"Payable days"},{key:"gross_salary",label:"Gross",render:x=>money(x.gross_salary)},{key:"total_deductions",label:"Deductions",render:x=>money(x.total_deductions)},{key:"net_salary",label:"Net salary",render:x=><b>{money(x.net_salary)}</b>},{key:"status",label:"Status",render:x=><StatusPill value={x.status}/>}]} actions={x=>emp?<button className="icon-btn" title="View payslip" onClick={()=>notify(`Payslip #${x.id}: Net ${money(x.net_salary)}`)}><Eye size={15}/></button>:<>{x.status==="draft"&&user.role==="admin"&&<button className="btn btn-xs btn-success" onClick={()=>action(()=>api.patch(`/payroll/${x.id}/approve`),"Payroll approved")}><Check size={14}/> Approve</button>}{x.status==="approved"&&user.role==="admin"&&<button className="btn btn-xs btn-primary" onClick={()=>action(()=>api.patch(`/payroll/${x.id}/mark-paid`),"Payroll marked paid")}><CheckCheck size={14}/> Mark paid</button>}</>}/></SectionPanel>{modal&&<FormModal title="Generate payroll" fields={[{name:"period_month",label:"Payroll month",type:"number",required:true,default:month},{name:"period_year",label:"Payroll year",type:"number",required:true,default:year},{name:"employee_id",label:"Employee ID (optional)",type:"number",placeholder:"Leave blank for all active employees"}]} onClose={()=>setModal(false)} onSubmit={v=>api.post("/payroll/generate",{period_month:Number(v.period_month),period_year:Number(v.period_year),employee_id:v.employee_id?Number(v.employee_id):null})}/>}</div>}
function UsersPage({user,refreshKey,notify}){const employees=useResource("/employees/",refreshKey,{skip:0,limit:100});const [modal,setModal]=useState(false);const [created,setCreated]=useState(null);return <div className="stack-lg"><div className="action-strip"><div><b>Provision a workspace account</b><span>The backend exposes account creation for Admin and HR. It does not expose a user-list endpoint.</span></div><button className="btn btn-primary" onClick={()=>setModal(true)}><Plus size={16}/> Create account</button></div><SectionPanel><PanelTitle title="Account provisioning" subtitle="Link employee logins to an existing employee record"/><div className="provision-note"><ShieldCheck size={20}/><div><b>Role-based access is enforced by the API.</b><p>HR can create employee accounts. Admin can create HR or employee accounts. Employee accounts must be linked to an employee record.</p></div></div>{created&&<div className="created-account"><CheckCircle2 size={17}/><span>Account created: <b>{created.username}</b> · {titleCase(created.role)} · ID {created.id}</span></div>}</SectionPanel>{modal&&<FormModal title="Create user account" fields={[{name:"username",label:"Username",required:true},{name:"email",label:"Email",type:"email",required:true},{name:"password",label:"Temporary password",type:"password",required:true},{name:"role",label:"Role",options:(user.role==="admin"?[{value:"employee",label:"Employee"},{value:"hr",label:"HR"}]:[{value:"employee",label:"Employee"}]),required:true},{name:"employee_id",label:"Linked employee",options:employees.data.map(e=>({value:e.id,label:`${e.first_name} ${e.last_name} (#${e.id})`}))}]} onClose={()=>setModal(false)} onSubmit={async v=>{const response=await api.post("/users/",{...v,employee_id:v.employee_id?Number(v.employee_id):null});setCreated(response.data)}}/>}</div>}
function Audit({refreshKey}){const r=useResource("/audit-logs/",refreshKey,{skip:0,limit:100});return <SectionPanel><PanelTitle title="Audit trail" subtitle="Administrative activity recorded by the backend"/><DataTable loading={r.loading} error={r.error} rows={r.data} columns={[{key:"created_at",label:"Timestamp",render:x=>new Date(x.created_at).toLocaleString()},{key:"user_id",label:"User ID"},{key:"action",label:"Action",render:x=><StatusPill value={x.action}/>},{key:"resource_type",label:"Resource"},{key:"resource_id",label:"Resource ID"},{key:"description",label:"Description"}]}/></SectionPanel>}

export default App;
