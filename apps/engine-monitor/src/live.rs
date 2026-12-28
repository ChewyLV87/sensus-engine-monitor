// SPDX-License-Identifier: GPL-3.0-only
//! Explicit session, one bounded worker at a time; stale values are cleared.
use super::{Main, State, shell, unit};
use alloc::{format, rc::Rc, string::String, vec::Vec};
use core::cell::Cell;
use slint::{ComponentHandle, ModelRc, VecModel};

#[repr(C)]
#[derive(Default)]
struct Snapshot { milli: [i32; 11], present: u32 }
extern "C" { fn engine_live_fetch(ip: *const u8, key: *const u8, out: *mut Snapshot, detail: *mut i32) -> i32; }

fn clear(ui: &Main) {
    let state=ui.global::<State>();
    if state.get_live_present()!=0 {
        state.set_live_present(0);
        state.invoke_live_changed();
    }
}

fn key(text: &str) -> Option<[u8;25]> {
    if text.len()!=24 || !text.bytes().all(|b| b.is_ascii_digit()) { return None; }
    let mut key=[0;25];
    key[..24].copy_from_slice(text.as_bytes());
    Some(key)
}

fn error(result:i32,detail:i32)->String {
    match result {
        -6 if detail==10013 => "Network access denied. Stopped.".into(),
        -11 => "Secure random API unavailable. Stopped.".into(),
        -9 => "Invalid or unauthenticated sample. Stopped.".into(),
        -7 => "Phone timeout. Stopped.".into(),
        _ => format!("Link failed ({result}/{detail}). Stopped."),
    }
}

pub fn setup(ui:&Main) {
    let state=ui.global::<State>();
    let epoch=Rc::new(Cell::new(0u32));
    let last=Rc::new(Cell::new(0u32));
    let next=Rc::new(Cell::new(0u32));

    let weak=ui.as_weak(); let e=epoch.clone();
    state.on_live_stop(move || {
        e.set(e.get().wrapping_add(1));
        if let Some(ui)=weak.upgrade() {
            let state=ui.global::<State>();
            state.set_live_enabled(false);
            clear(&ui);state.invoke_live_changed();
            state.set_live_key("".into());
            state.set_live_status("Stopped. Enter phone pairing code.".into());
        }
    });
    let weak=ui.as_weak(); let e=epoch.clone();let n=next.clone();let l=last.clone();
    state.on_live_start(move || {
        let Some(ui)=weak.upgrade() else {return};
        let state=ui.global::<State>();
        if state.get_live_busy() || state.get_wifi_busy() || state.get_live_enabled(){return}
        if super::wifi::private_ipv4(state.get_wifi_address().as_str()).is_none() {
            state.set_live_status("Enter a private IPv4 address.".into());return
        }
        if key(state.get_live_key().as_str()).is_none() {
            state.set_live_status("Enter 24 digit pairing code.".into());return
        }
        e.set(e.get().wrapping_add(1));n.set(shell::now());l.set(shell::now());
        state.set_demo(false);state.set_replay_active(false);state.set_live_enabled(true);
        clear(&ui);state.invoke_live_changed();
        state.set_live_status("Connecting to phone...".into());
    });

    let weak=ui.as_weak();
    state.on_live_poll(move || {
        let Some(ui)=weak.upgrade() else {return};
        let state=ui.global::<State>();
        if !state.get_live_enabled(){return}
        let now=shell::now();
        if now.wrapping_sub(last.get())>5000 {clear(&ui);}
        if state.get_live_busy() || state.get_wifi_busy() || (now.wrapping_sub(next.get()) as i32)<0 {return}
        let Some(ip)=super::wifi::private_ipv4(state.get_wifi_address().as_str()) else {state.invoke_live_stop();return};
        let Some(secret)=key(state.get_live_key().as_str()) else {state.invoke_live_stop();return};
        state.set_live_busy(true);
        let edition=epoch.get();
        let (e,l,n)=(epoch.clone(),last.clone(),next.clone());
        let weak=ui.as_weak();
        let task=unit::background(move |_|{
            let mut s=Snapshot::default();let mut detail=0;
            let result=unsafe{engine_live_fetch(ip.as_ptr(),secret.as_ptr(),&mut s,&mut detail)};
            (result,detail,s)
        },move |news|{
            if let unit::News::Done((result,detail,snap))=news {
                let Some(ui)=weak.upgrade() else {return};
                let state=ui.global::<State>();state.set_live_busy(false);
                if e.get()!=edition || !state.get_live_enabled(){return}
                if result!=1 {
                    state.invoke_live_stop();state.set_live_status(error(result,detail).into());return
                }
                let values:Vec<f32>=snap.milli.into_iter().map(|x|x as f32/1000.).collect();
                state.set_live_values(ModelRc::from(Rc::new(VecModel::from(values))));
                state.set_live_present(snap.present as i32);
                state.invoke_live_changed();
                state.set_live_status(if snap.present!=0 {"Authenticated live data"} else {"Connected. No supported readings yet."}.into());
                l.set(shell::now());n.set(shell::now().wrapping_add(900));
            }
        });
        if task.is_none(){state.set_live_busy(false);state.invoke_live_stop();state.set_live_status("Unable to start link worker.".into());}
    });
}
