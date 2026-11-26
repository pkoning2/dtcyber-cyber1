-------------------------------------------------------------------------------
--
-- CDC 6600 model
--
-- Copyright (C) 2008-2017 by Paul Koning
--
-- 6600 system clock source.  This is a 20 phase clock, with phases
-- offset by multiples of 5 ns.  The 6600 design is described as
-- having a four-phase clock, but at the detail level that is not
-- accurate, certainly not in the CPU.  The actual clock phases are
-- documented as multiples of a 5 ns offset from some reference phase.
-- Here we generate all those, with sysclk(0) corresponding to the t00
-- phase, and up from there.  sysclk(20) and up are the inverted
-- versions of those clock signals.
-- 
-------------------------------------------------------------------------------

use work.sigs.all;

entity sysclock is
  
  port (
    sysclk : out logicbus (0 to 39));

end sysclock;

architecture beh of sysclock is
begin  -- beh
  clk: process
    variable phase : integer := 0;
    variable i, j : integer;
  begin
    while TRUE loop
      sysclk (0 to 19) <= (others => '0');
      sysclk (20 to 39) <= (others => '1');
      for i in 0 to 4 loop
        j := phase - i;
        if j < 0 then j := j + 20; end if;
        sysclk (j) <= '1';
        sysclk (j + 20) <= '0';
      end loop;
      if phase = 19 then
        phase := 0;
      else
        phase := phase + 1;
      end if;
      wait for 5 ns;
    end loop;
  end process clk;
end beh;
