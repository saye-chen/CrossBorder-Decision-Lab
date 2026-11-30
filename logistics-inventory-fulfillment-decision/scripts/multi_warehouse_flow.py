#!/usr/bin/env python3
import math
from common import main,n
def run(d):
    demands={x["id"]:n(x,"demand") for x in d.get("destinations",[])}
    warehouses={x["id"]:n(x,"capacity") for x in d.get("warehouses",[])}
    hubs={x["id"]:n(x,"capacity") for x in d.get("intermediate_hubs",[])}
    source="__S__";sink="__T__";graph={}
    def edge(u,v,cap,cost,meta=None):
        graph.setdefault(u,[]);graph.setdefault(v,[]);a=[v,cap,cost,len(graph[v]),meta];b=[u,0,-cost,len(graph[u]),None];graph[u].append(a);graph[v].append(b)
    for w,cap in warehouses.items(): edge(source,"W:"+w,cap,0)
    for h,cap in hubs.items():
        # Split intermediate hub into H_in -> H_out to enforce 3PL throughput capacity
        edge("Hin:"+h,"Hout:"+h,cap,n(next(x for x in d["intermediate_hubs"] if x["id"]==h),"handling_cost",0))
    for dst,qty in demands.items(): edge("D:"+dst,sink,qty,0)
    for a in d.get("arcs",[]):
        if not a.get("compliance_pass",False): continue
        if a.get("warehouse") not in warehouses or a.get("destination") not in demands: raise ValueError("unknown warehouse or destination")
        unit_cost=n(a,"unit_cost")+n(a,"placement_fee",0)
        edge("W:"+a["warehouse"],"D:"+a["destination"],n(a,"capacity"),unit_cost,("direct",a["warehouse"],a["destination"],unit_cost))
    for a in d.get("warehouse_to_hub_arcs",[]):
        if not a.get("compliance_pass",False): continue
        if a.get("warehouse") not in warehouses or a.get("hub") not in hubs: raise ValueError("unknown warehouse or hub")
        unit_cost=n(a,"unit_cost")
        edge("W:"+a["warehouse"],"Hin:"+a["hub"],n(a,"capacity"),unit_cost,("to_hub",a["warehouse"],a["hub"],unit_cost))
    for a in d.get("hub_to_destination_arcs",[]):
        if not a.get("compliance_pass",False): continue
        if a.get("hub") not in hubs or a.get("destination") not in demands: raise ValueError("unknown hub or destination")
        unit_cost=n(a,"unit_cost")+n(a,"placement_fee",0)
        edge("Hout:"+a["hub"],"D:"+a["destination"],n(a,"capacity"),unit_cost,("from_hub",a["hub"],a["destination"],unit_cost))
    total=0;sent=0;target=sum(demands.values())
    while sent+1e-9<target:
        dist={source:0};parent={};nodes=list(graph)
        for _ in range(len(nodes)-1):
            changed=False
            for u in nodes:
                if u not in dist: continue
                for i,e in enumerate(graph[u]):
                    if e[1]>1e-9 and (e[0] not in dist or dist[e[0]]>dist[u]+e[2]+1e-12): dist[e[0]]=dist[u]+e[2];parent[e[0]]=(u,i);changed=True
            if not changed: break
        if sink not in parent: break
        qty=target-sent;v=sink
        while v!=source: u,i=parent[v];qty=min(qty,graph[u][i][1]);v=u
        v=sink
        while v!=source:
            u,i=parent[v];e=graph[u][i];e[1]-=qty;graph[v][e[3]][1]+=qty;total+=qty*e[2];v=u
        sent+=qty
    flows=[];hub_flows=[];remaining={}
    for w,cap in warehouses.items():
        used=cap-next(e[1] for e in graph[source] if e[0]=="W:"+w);remaining[w]=round(cap-used,6)
        for e in graph["W:"+w]:
            if e[4] and graph[e[0]][e[3]][1]>1e-9:
                meta=e[4];q=round(graph[e[0]][e[3]][1],6)
                if meta[0]=="direct":
                    flows.append({"warehouse":meta[1],"destination":meta[2],"qty":q,"unit_cost":meta[3]})
                else:
                    hub_flows.append({"stage":"to_hub","from":meta[1],"to":meta[2],"qty":q,"unit_cost":meta[3]})
    for h in hubs:
        for e in graph["Hout:"+h]:
            if e[4] and graph[e[0]][e[3]][1]>1e-9:
                meta=e[4];q=round(graph[e[0]][e[3]][1],6)
                hub_flows.append({"stage":"from_hub","from":meta[1],"to":meta[2],"qty":q,"unit_cost":meta[3]})
    delivered={k:0 for k in demands}
    for f in flows: delivered[f["destination"]]+=f["qty"]
    for f in hub_flows:
        if f["stage"]=="from_hub": delivered[f["to"]]+=f["qty"]
    unmet={k:round(v-delivered[k],6) for k,v in demands.items() if v-delivered[k]>1e-9}
    out={"flows":flows,"total_cost":round(total,6),"unmet":unmet,"decision":"pass" if not unmet else "blocked","remaining_warehouse_capacity":remaining}
    if hub_flows:
        out["two_echelon_flows"]=hub_flows
    if "container_cube_cbm" in d and "unit_cube_cbm" in d:
        cont=n(d,"container_cube_cbm");ucube=n(d,"unit_cube_cbm")
        if cont<=0 or ucube<=0: raise ValueError("container_cube_cbm and unit_cube_cbm must be positive")
        total_cube=sent*ucube
        containers_needed=math.ceil(max(0.0,total_cube-1e-9)/cont) if sent>0 else 0
        out["container_loading"]={
            "shipped_units":round(sent,6),
            "total_cube_cbm":round(total_cube,6),
            "containers_needed":containers_needed,
            "container_utilization":round(total_cube/(containers_needed*cont),6) if containers_needed else 0.0,
        }
    return out
if __name__=="__main__":main(run)
