// SPDX-License-Identifier: GPL-3.0-only
#![no_std]
extern crate alloc;
use alloc::{format, rc::Rc, string::String, vec::Vec};
use core::cell::RefCell;
use slint::{ComponentHandle, Model, ModelRc, VecModel};
slint::include_modules!();
mod shell;
mod unit;
mod prefs;
mod diagnostics_recording;
mod wifi;
mod live;
use prefs::Prefs;

extern "C" { fn engine_bt_probe(detail: *mut i32) -> i32; }

// Old Engine Monitor defaults; demonstration only, never inferred from the car.
const METRICS: [(&str,&str,&str,f32,f32,f32,&str,&str);11] = [
 ("Boost pressure","bar","1.42",1.42,0.,4.,"0","4"), ("Horsepower","hp","186",186.,0.,400.,"0","400"),
 ("Torque","Nm","412",412.,0.,600.,"0","600"), ("Coolant temp","°C","92",92.,50.,130.,"50","130"),
 ("Oil temp","°C","98",98.,40.,130.,"40","130"), ("G-Force","g","0.18",0.18,0.,2.,"0","2"),
 ("DPF soot","g","4.4",4.4,0.,15.,"0","15"), ("Fuel consumption","L/100 km","7.4",7.4,0.,25.,"0","25"),
 ("Oil level","%","100",100.,0.,100.,"0","100"), ("AdBlue level","%","68",68.,0.,100.,"0","100"),
 ("12V battery","V","14.5",14.5,10.,16.,"10","16") ];
const SHORT_NAMES: [&str; 11] = ["TURBO BOOST","POWER","TORQUE","COOLANT","OIL TEMP","G-FORCE","DPF SOOT","FUEL","OIL LEVEL","ADBLUE","12V BATTERY"];
fn refresh_gauges(ui: &Main, p: Prefs, demo: bool) {
    let state=ui.global::<State>();
    let boost = state.get_demo_boost();
    let replay = !demo && state.get_replay_active();
    let frame = diagnostics_recording::FRAMES.get(state.get_replay_frame().max(0) as usize);
    let rows: Vec<Gauge>=p.order.iter().map(|&i| {
        let (name,unit,example,v,min,max,low,high)=METRICS[i];
        let v = if i == 0 { boost.clamp(0.,4.) } else { v };
        let recorded = if replay { frame.and_then(|f| f[i]) } else { None };
        let live = !demo && !replay && state.get_live_enabled();
        let real = if live && (state.get_live_present() & (1i32 << i)) != 0 { state.get_live_values().row_data(i) } else { None };
        let value = if demo { Some(v) } else { recorded.or(real) };
        let readout = if demo { if i == 0 {format!("{v:.2}")} else {example.into()} }
                      else if let Some(m)=value { match i { 0 | 5 | 10 => format!("{m:.2}"), 3 | 4 | 6 | 7 => format!("{m:.1}"), _ => format!("{m:.0}") } } else {"N/A".into()};
        Gauge { label: (if live && i == 10 { "ECU supply" } else if live && i == 1 { "Estimated power" } else if live && i == 0 { "Boost above ambient" } else {name}).into(), short_name: (if live && i == 10 { "ECU SUPPLY" } else if live && i == 1 { "EST. POWER" } else {SHORT_NAMES[i]}).into(), metric_id:i as i32, unit:unit.into(), readout:readout.into(), valid:value.is_some(),
          fraction:value.map(|x| ((x-min)/(max-min)).clamp(0.,1.)).unwrap_or(0.), low:low.into(), high:high.into() }
    }).collect();
    state.set_gauges(ModelRc::from(Rc::new(VecModel::from(rows))));
    state.set_demo(demo);
}
fn apply_style(ui: &Main, p: Prefs) {
    let state=ui.global::<State>();
    state.set_style(p.style as i32);
    let look=ui.global::<Look>(); look.set_mode(0); look.set_accent(match p.style {0=>4,2=>1,3=>2,_=>2}); look.invoke_show();
}
fn refresh(ui: &Main, p: Prefs, demo: bool) {
    refresh_gauges(ui,p,demo);
    let state=ui.global::<State>();
    state.set_order(ModelRc::from(Rc::new(VecModel::from(p.order.iter().map(|&i|i as i32).collect::<Vec<_>>()))));
    state.set_count(p.count as i32); apply_style(ui,p);
}
fn save(p: Prefs) {
    let mut s=format!("{} {}",p.count,p.style);
    for i in p.order { s.push_str(&format!(" {i}")); }
    unit::later("engine-prefs-ref",s.into_bytes());
}
pub struct AppHooks;
impl shell::Hooks for AppHooks {
    fn start(ui: &Main) {
        let p=unit::load("engine-prefs-ref").and_then(|b|String::from_utf8(b).ok()).and_then(|s|Prefs::parse(&s)).unwrap_or_default();
        let prefs=Rc::new(RefCell::new(p));
        ui.global::<State>().set_replay_total(diagnostics_recording::FRAMES.len() as i32);
        ui.global::<State>().set_replay_label(diagnostics_recording::LABEL.into());
        refresh(ui,p,false);
        wifi::setup(ui);
        live::setup(ui);
        let state=ui.global::<State>();
        let weak = ui.as_weak();
        state.on_check_bt(move || {
            let Some(ui) = weak.upgrade() else { return };
            let state = ui.global::<State>();
            if state.get_bt_busy() { return; }
            state.set_bt_busy(true);
            state.set_bt_status("Checking OS Bluetooth provider...".into());
            let weak = ui.as_weak();
            let task = unit::background(|_| {
                let mut detail = 0i32;
                let result = unsafe { engine_bt_probe(&mut detail) };
                (result, detail)
            }, move |news| {
                if let unit::News::Done((result, detail)) = news {
                    let msg: String = match result {
                        1 => "RFCOMM socket available. Not connected.".into(),
                        -1 => "Bluetooth network library unavailable.".into(),
                        -2 => "Bluetooth API unavailable.".into(),
                        -3 => format!("Bluetooth startup failed ({detail})."),
                        -4 => format!("RFCOMM socket rejected ({detail})."),
                        -5 => format!("Bluetooth cleanup failed ({detail})."),
                        _ => "Bluetooth support unknown.".into(),
                    };
                    shell::log(&format!("[bluetooth] {msg}"));
                    if let Some(ui) = weak.upgrade() {
                        let state = ui.global::<State>();
                        state.set_bt_busy(false);
                        state.set_bt_status(msg.into());
                    }
                }
            });
            if task.is_none() {
                state.set_bt_busy(false);
                state.set_bt_status("Unable to start Bluetooth check.".into());
            }
        });
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_choose_slot(move |slot,metric| { if let Some(ui)=weak.upgrade() { let mut p=data.borrow_mut(); p.assign(slot,metric); save(*p); refresh(&ui,*p,ui.global::<State>().get_demo()); } });
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_choose_count(move |n| { if let Some(ui)=weak.upgrade() { let mut p=data.borrow_mut(); if (2..=10).contains(&n) {p.count=n as usize;} save(*p); refresh(&ui,*p,ui.global::<State>().get_demo()); } });
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_choose_style(move |n| { if let Some(ui)=weak.upgrade() {let mut p=data.borrow_mut(); if (0..=4).contains(&n) {p.style=n as usize;} save(*p); apply_style(&ui,*p);} });
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_choose_demo(move |on| {if let Some(ui)=weak.upgrade() {if on { ui.global::<State>().invoke_live_stop(); } if ui.global::<State>().get_demo() != on {
            if on { ui.global::<State>().set_replay_active(false); }
            refresh_gauges(&ui,*data.borrow(),on);
        }} });
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_choose_replay(move |on| {if let Some(ui)=weak.upgrade() {
            let state=ui.global::<State>();
            if on { state.invoke_live_stop(); }
            if state.get_replay_active() != on {
                state.set_replay_active(on);
                refresh_gauges(&ui,*data.borrow(),false);
            }
        }});
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_replay_step(move |step| {if let Some(ui)=weak.upgrade() {
            let state=ui.global::<State>();
            if state.get_replay_active() {
                let n = (state.get_replay_frame() + step.clamp(-1,1)).clamp(0,(state.get_replay_total()-1).max(0));
                state.set_replay_frame(n); refresh_gauges(&ui,*data.borrow(),false);
            }
        }});
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_boost_changed(move || {if let Some(ui)=weak.upgrade() {if ui.global::<State>().get_demo() {refresh_gauges(&ui,*data.borrow(),true);}} });
        let (weak, data)=(ui.as_weak(),prefs.clone());
        state.on_live_changed(move || { if let Some(ui)=weak.upgrade() { refresh_gauges(&ui,*data.borrow(),ui.global::<State>().get_demo()); } });
        let weak=ui.as_weak();
        state.on_reset(move || {if let Some(ui)=weak.upgrade() {ui.global::<State>().invoke_live_stop(); let p=Prefs::default(); *prefs.borrow_mut()=p; save(p); ui.global::<State>().set_edit_slot(-1); ui.global::<State>().set_replay_active(false); ui.global::<State>().set_replay_frame(0); refresh(&ui,p,false); ui.global::<State>().set_demo_boost(1.42);}});
    }
    fn tick(ui:&Main) { ui.global::<State>().invoke_live_poll(); }
    fn hidden(ui:&Main) { let state=ui.global::<State>(); if state.get_live_enabled() || state.get_live_busy() {state.invoke_live_stop();} }
}


