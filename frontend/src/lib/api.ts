import type { Answer } from '../types'

export const api=async<T,>(path:string,init:RequestInit={}):Promise<T>=>{
 const response=await fetch(`/api/v1${path}`,{...init,credentials:'include',headers:{...(init.body?{'Content-Type':'application/json'}:{}),...init.headers}})
 if(!response.ok){let message=`Request failed (${response.status})`;try{message=(await response.json()).detail||message}catch{};throw new Error(message)}
 if(response.status===204)return undefined as T
 const type=response.headers.get('content-type')||'';return (type.includes('json')?response.json():response.blob()) as Promise<T>
}
export const send=(method:string,body?:unknown):RequestInit=>({method,...(body===undefined?{}:{body:JSON.stringify(body)})})
export const emptyAnswer=():Answer=>({answer:'',notes:'',evidence_reference:'',evidence_status:'Not provided',na_reason:'',evidence_ids:[]})
export const severityClass=(value:string)=>value.toLowerCase().replaceAll(' ','-')

