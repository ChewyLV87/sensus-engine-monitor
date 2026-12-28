// SPDX-License-Identifier: GPL-3.0-only
//! Manually triggered synthetic link test. Never changes the live gauge model.
use super::{Main, State, unit};
use alloc::{format, rc::Rc, string::String, vec::Vec};
use core::cell::Cell;
use slint::{ComponentHandle, ModelRc, SharedString, VecModel};

#[repr(C)]
#[derive(Default)]
struct Snapshot {
    coolant_c10: i32,
    oil_c10: i32,
    gearbox_c10: i32,
    battery_mv: i32,
    boost_abs_mbar: i32,
    present: u32,
}
extern "C" {
    fn engine_wifi_test_fetch(ip: *const u8, out: *mut Snapshot, detail: *mut i32) -> i32;
}

pub(super) fn private_ipv4(text: &str) -> Option<[u8; 4]> {
    if text.len() > 15 { return None; }
    let mut parts = text.split('.');
    let mut ip = [0u8; 4];
    for value in &mut ip {
        let part = parts.next()?;
        if part.is_empty() || part.len() > 3 || !part.bytes().all(|b| b.is_ascii_digit()) ||
            (part.len() > 1 && part.as_bytes()[0] == b'0') { return None; }
        *value = part.parse().ok()?;
    }
    if parts.next().is_some() { return None; }
    if ip[0] == 10 || (ip[0] == 172 && (16..=31).contains(&ip[1])) || (ip[0] == 192 && ip[1] == 168) {
        Some(ip)
    } else { None }
}

fn readings(ui: &Main, snapshot: &Snapshot) {
    let values = [
        format!("{:.1} °C", snapshot.coolant_c10 as f32 / 10.0),
        format!("{:.1} °C", snapshot.oil_c10 as f32 / 10.0),
        format!("{:.1} °C", snapshot.gearbox_c10 as f32 / 10.0),
        format!("{:.2} V", snapshot.battery_mv as f32 / 1000.0),
        format!("{:.3} bar", snapshot.boost_abs_mbar as f32 / 1000.0),
    ];
    let model: Vec<SharedString> = values.into_iter().enumerate().map(|(i, s)| {
        if snapshot.present & (1u32 << i) != 0 { s.into() } else { "N/A".into() }
    }).collect();
    ui.global::<State>().set_wifi_values(ModelRc::from(Rc::new(VecModel::from(model))));
}

fn status(result: i32, detail: i32) -> String {
    match result {
        1 => "Test sample received.".into(),
        -1 => "Enter a private IPv4 address.".into(),
        -2 | -3 => "OS network API unavailable.".into(),
        -4 => format!("Network startup failed ({detail})."),
        -5 => format!("Socket unavailable ({detail})."),
        -6 if detail == 10013 => "Network access denied (10013).".into(),
        -6 => format!("Connection failed ({detail})."),
        -7 => "Connection timed out.".into(),
        -8 => format!("Transfer failed ({detail})."),
        -9 => "Invalid test snapshot.".into(),
        -10 => "Network cleanup failed.".into(),
        _ => "Link test failed.".into(),
    }
}

pub fn setup(ui: &Main) {
    let state = ui.global::<State>();
    let edits = Rc::new(Cell::new(0u32));
    let weak = ui.as_weak();
    let edited = edits.clone();
    state.on_wifi_edited(move || {
        edited.set(edited.get().wrapping_add(1));
        if let Some(ui) = weak.upgrade() {
            ui.global::<State>().invoke_live_stop();
            readings(&ui, &Snapshot::default());
            let state = ui.global::<State>();
            if !state.get_wifi_busy() {
                state.set_wifi_status("Ready to test. Verify phone IP.".into());
            }
        }
    });
    let weak = ui.as_weak();
    state.on_wifi_test(move || {
        let Some(ui) = weak.upgrade() else { return };
        let state = ui.global::<State>();
        if state.get_wifi_busy() || state.get_live_busy() || state.get_live_enabled() { return; }
        readings(&ui, &Snapshot::default());
        let Some(ip) = private_ipv4(state.get_wifi_address().as_str()) else {
            state.set_wifi_status("Enter a private IPv4 address.".into());
            return;
        };
        state.set_wifi_busy(true);
        state.set_wifi_status("Checking link...".into());
        let edition = edits.get();
        let edits = edits.clone();
        let weak = ui.as_weak();
        let task = unit::background(move |_| {
            let mut snapshot = Snapshot::default();
            let mut detail = 0i32;
            let result = unsafe { engine_wifi_test_fetch(ip.as_ptr(), &mut snapshot, &mut detail) };
            (result, detail, snapshot)
        }, move |news| {
            if let unit::News::Done((result, detail, snapshot)) = news {
                if let Some(ui) = weak.upgrade() {
                    let state = ui.global::<State>();
                    state.set_wifi_busy(false);
                    // Discard the result if the user changed the destination while waiting.
                    if edits.get() != edition {
                        readings(&ui, &Snapshot::default());
                        state.set_wifi_status("Address changed. Test again.".into());
                        return;
                    }
                    if result == 1 { readings(&ui, &snapshot); }
                    else { readings(&ui, &Snapshot::default()); }
                    state.set_wifi_status(status(result, detail).into());
                }
            }
        });
        if task.is_none() {
            state.set_wifi_busy(false);
            state.set_wifi_status("Unable to start link test.".into());
        }
    });
}

