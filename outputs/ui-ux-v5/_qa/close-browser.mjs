import {browser} from './cdp.mjs';let b=await browser();await b.cdp.send('Browser.close').catch(()=>{});await b.close();
