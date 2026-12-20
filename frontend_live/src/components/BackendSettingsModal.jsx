import {useRoadDamage} from '../context/RoadDamageContext';
export function BackendSettingsModal() {
 const {isSettingsOpen,setIsSettingsOpen,apiBaseUrl,backendHealth,refreshHealth,bumpDataRevision}=useRoadDamage();
 if(!isSettingsOpen) return null;
 return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
 <div className="w-full max-w-lg rounded-xl bg-white p-6 space-y-4">
 <h2 className="text-lg font-semibold">FastAPI Backend Configuration</h2>
 <p className="text-sm break-all">{apiBaseUrl}</p>
 <p className="text-sm">{backendHealth.message}</p>
 <p className="text-sm">Live mode only. No sample predictions or automatic offline fallback.</p>
 <div className="flex gap-3"><button className="rounded bg-slate-900 text-white px-4 py-2" onClick={async()=>{await refreshHealth();bumpDataRevision();}}>Test connection</button><button className="rounded border px-4 py-2" onClick={()=>setIsSettingsOpen(false)}>Done</button></div>
 </div></div>;
}
