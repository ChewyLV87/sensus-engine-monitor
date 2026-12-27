// SPDX-License-Identifier: GPL-3.0-only
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub struct Prefs { pub order: [usize; 11], pub count: usize, pub style: usize }
impl Default for Prefs { fn default() -> Self { Self { order: [0,2,1,3,4,6,8,9,7,5,10], count: 10, style: 2 } } }
impl Prefs {
    pub fn parse(raw: &str) -> Option<Self> {
        if raw.len() > 80 { return None }
        let mut v = raw.split(' ');
        let count = v.next()?.parse::<usize>().ok()?;
        let style = v.next()?.parse::<usize>().ok()?;
        if !(2..=10).contains(&count) || style > 4 { return None }
        let mut seen = [false; 11]; let mut order = [0; 11];
        for item in &mut order { let n = v.next()?.parse::<usize>().ok()?; if n >= 11 || seen[n] { return None } seen[n] = true; *item = n; }
        if v.next().is_some() { return None }
        Some(Self { order,count,style })
    }
    pub fn assign(&mut self, slot: i32, metric: i32) {
        if slot < 0 || slot as usize >= self.count || !(0..11).contains(&metric) { return }
        if let Some(other) = self.order.iter().position(|&n| n == metric as usize) { self.order.swap(slot as usize, other); }
    }
}
#[cfg(test)] mod tests {
    use super::*;
    #[test] fn rejects_bad() { for s in ["", "6 1 0", "1 0 0 1 2 3 4 5 6 7 8 9 10", "6 5 0 1 2 3 4 5 6 7 8 9 10", "6 1 0 0 2 3 4 5 6 7 8 9 10"] { assert!(Prefs::parse(s).is_none()); } }
    #[test] fn swaps() { let mut p=Prefs::default(); p.assign(0,2); assert_eq!(p.order[0],2); assert_eq!(p.order[1],0); p.assign(0,9); assert_eq!(p.order[0],9); assert_eq!(p.order[7],2); let before=p; p.assign(-1,1); p.assign(10,4); assert_eq!(p,before); }
    #[test] fn loads() { assert_eq!(Prefs::parse("10 2 0 2 1 3 4 6 8 9 7 5 10"), Some(Prefs::default())); }
}
