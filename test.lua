-- MAME: inspect the player after it finishes each cue. No CPU speed overrides.
local dest=os.getenv("HC_OUT")
local machine, cpu, mem, observer, vram, started, desktop, apple, speaker
local firstSelect, ending, previousEdge, demoTime
local frame, last=0,-1
local pixels={}
local gs=os.getenv("HC_SHR")=="1"
local iigs=os.getenv("HC_IIGS")=="1"
local quitHelp=os.getenv("HC_QUIT_HELP")=="1"
local seedBorder, borderWrites
local record=os.getenv("HC_RECORD")
local title=tonumber(os.getenv("HC_TITLE"))
local total=tonumber(os.getenv("HC_TICKS"))
local keyboard=total+216
local spinFrames=0
local function snap(tag)
    machine.screens[":screen"]:snapshot(dest.."/"..tag..".png")
end
local function byte(n) return mem:read_u8(n) end
local function finished(_,id)
    if cpu.state.PC.value >= 0xe00 or byte(0x7c)~=0xac or id~=byte(0x79) then return end
    last=id
    local manual=byte(0x7b)==1
    if demoTime and id>=title-11 and id<=title then
        print("POSE",id,machine.time:as_double()-demoTime)
    end
    if manual then
        if id==0 and not desktop then desktop=frame end
        if id<title then return end
        if not ending then ending=frame end
        if id==title then return end
    end
    if not started then
        if id~=0 then return end
        started=frame
        demoTime=machine.time:as_double()
        print("DEMO",demoTime)
    end
    local t=frame-started
    if id==1 then
        if firstSelect then print("LOOP",frame-firstSelect) else firstSelect=frame end
    end
    if t<total-3 or manual then
        local name=tostring(id)
        if manual then
            print("SPIN",id,frame-ending)
            name="spin-"..spinFrames
            spinFrames=spinFrames+1
        else
            print("CUE",id,t)
        end
        local buf
        if gs then
            -- A debugger read of 32K of E1 memory charges 32K slow bus
            -- cycles in MAME. Collect stores instead so timing stays real.
            buf=table.concat(pixels)
        else
            -- At this instruction 80STORE is on and PAGE1 is selected.
            -- Inspect the two planes, restoring PAGE1 before resuming.
            buf=mem:read_range(0x2000,0x3fff,8)
            mem:write_u8(0xc055,0)
            buf=buf..mem:read_range(0x2000,0x3fff,8)
            mem:write_u8(0xc054,0)
        end
        local f=assert(io.open(dest.."/"..name..".bin","wb"))
        f:write(buf)
        f:close()
    end
end
local shots={[25]="desktop",[150]="open",[258]="chain",[285]="text",[340]="detail",
             [450]="boxes",[505]="leader",[1590]="result",[keyboard+10]="manual",[keyboard+50]="selected"}
local function shot(label)
    print("SHOT",label,last,byte(0x7b))
    snap(label)
end
local function toggle(t,key)
    if t==0 then apple:set_value(1) end
    if t==10 then machine.natkeyboard:post(key or "d") end
    if t==36 then apple:set_value(0) end
end
emu.register_frame_done(function()
    frame=frame+1
    if not machine then
        machine=manager.machine
        cpu=machine.devices[":maincpu"]
        mem=cpu.spaces.program
        for name,port in pairs(machine.ioport.ports) do
            apple=apple or port.fields["Open Apple"] or port.fields["Command / Open Apple"] or port.fields["Command"]
            if name:find("a2_video_config") and port.fields["Monitor type"] then
                port.fields["Monitor type"].user_value=4
            end
        end
        observer=mem:install_write_tap(0x7d,0x7d,"hc_done",finished)
        if iigs then
            -- Give the loader a visibly nonblack border to save and restore.
            seedBorder=mem:install_write_tap(0x84,0x84,"hc_seed",function()
                local pc=cpu.state.PC.value
                if pc>=0x2000 and pc<0x2100 then
                    mem:write_u8(0xc034,(byte(0xc034)&0xf0)|6)
                end
            end)
            borderWrites=mem:install_write_tap(0xc034,0xc034,"hc_border",function(_,v)
                local pc=cpu.state.PC.value
                if pc>=0x800 and pc<0xe00 then print("BORDER",v&15) end
            end)
        end
        speaker=mem:install_read_tap(0xc030,0xc030,"hc_tone",function()
            if demoTime then
                local now=machine.time:as_double()-demoTime
                if not previousEdge or now-previousEdge>0.005 then print("TONE",now) end
                previousEdge=now
            end
        end)
        if gs then
            vram=mem:install_write_tap(0xe12000,0xe19cff,"hc_video",function(addr,v)
                pixels[addr-0xe11fff]=string.char(v)
            end)
        end
    end
    if not desktop then
        if frame==880 then snap("boot") end
        if frame>2400 then snap("timeout");machine:exit() end
        return
    end
    if iigs and (not ending or frame-ending<=1010) and (byte(0xc034)&15)~=0 then
        print("NONBLACK",frame)
        machine:exit()
    end
    if frame-desktop==8 then shot("beforeHelp") end
    -- Keep Open Apple down across different letters and a second press
    -- of the same letter. Only the letter needs to come up.
    if frame-desktop==12 then apple:set_value(1) end
    if frame-desktop==22 then machine.natkeyboard:post("h") end
    if frame-desktop==56 then
        shot("help")
        local f=assert(io.open(dest.."/help.bin","wb"))
        f:write(mem:read_range(0x400,0x7ff,8))
        f:close()
    end
    if frame-desktop==70 then machine.natkeyboard:post("i") end
    if frame-desktop==98 then shot("idle") end
    if frame-desktop==110 then machine.natkeyboard:post("i") end
    if frame-desktop==140 then shot("reopened") end
    if frame-desktop==160 then machine.natkeyboard:post("d") end
    if frame-desktop==186 then apple:set_value(0) end
    if not started then
        if frame-desktop>300 then shot("failed");machine:exit() end
        return
    end
    local t=frame-started
    if record=="1" and t>=2 and t<=total+1 then snap(string.format("movie-%04d",t-2)) end
    if record=="keyboard" and t>=keyboard then
        if t==keyboard then print("KEYBOARD",machine.time:as_double()) end
        snap(string.format("movie-%04d",t-keyboard))
    end
    if shots[t] then shot(shots[t]) end
    if t==230 or t==930 then machine.natkeyboard:post(" ") end
    -- Open Info on the second pass, with the folder selected. A running
    -- demo would open the window before we dismiss the page.
    toggle(t-total-58,"i")
    if t==total+102 then shot("info") end
    if t==total+108 then machine.natkeyboard:post(string.char(27)) end
    if t==total+120 then shot("resumed") end
    toggle(t-keyboard+80)
    if t==keyboard+20 then machine.natkeyboard:post("d") end
    -- Type through every keyboard stop, including during the turn.
    if t>=keyboard+60 and not ending and t%18==0 then machine.natkeyboard:post("a") end
    if ending then
        local e=frame-ending
        if e==14 or e==96 or e==175 or e==460 or e==935 then machine.natkeyboard:post("s") end
        if e==15 then shot("title") end
        if e==175 then shot("paused") end
        if e==259 then shot("turn") end
        if e==750 or e==772 then
            print("GUARD",e,byte(0x82)+256*byte(0x83),last)
        end
        if e==1010 then shot("reset") end
        if quitHelp then
            toggle(e-1020,"h")
        elseif os.getenv("HC_QUIT_DEMO")=="1" then
            toggle(e-1020,"d")
        end
        toggle(e-1070,"q")
        if e==1230 then
            snap("quit")
            -- ProDOS's 80-column selector splits each row across both banks.
            mem:write_u8(0xc001,0)
            mem:write_u8(0xc055,0)
            local aux=mem:read_range(0x400,0x7ff,8)
            mem:write_u8(0xc054,0)
            local main=mem:read_range(0x400,0x7ff,8)
            for row=0,23 do
                local start=1+(row%8)*128+(row//8)*40
                local line=""
                for i=start,start+39 do
                    for _,n in ipairs({aux:byte(i)&127,main:byte(i)&127}) do
                        line=line..string.char(n<32 and n+64 or n)
                    end
                end
                if line:find("%S") then print("EXIT",line) end
            end
            print("COMPLETE",started)
            machine:exit()
        end
    end
    if t>keyboard+2500 then shot("timeout");machine:exit() end
end)
