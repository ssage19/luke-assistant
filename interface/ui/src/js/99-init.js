termInit();
itemsInit();
try{ inboxInit(); }catch(e){ console.warn('LUKE inbox:',e); }
try{ phoneInit(); }catch(e){ console.warn('LUKE phone:',e); }
try{ cardsInit(); }catch(e){ console.warn('LUKE cards:',e); }
boot();
