argparse --stop-nonopt 't/timeout=' 'e/wait-eof' -- $argv
or return $status

if test (count $argv) -eq 0
  cat $__help_file >&2
  return 1
end

if set --query _flag_wait_eof
  if set --query _flag_timeout
    gtimeout $_flag_timeout sponge | command $argv
  else
    sponge | command $argv
  end
else
  set --local t "-"
  if set --query _flag_timeout
    set t $_flag_timeout
  end
  perl -e '
    vec(my $r = "", fileno(STDIN), 1) = 1;
    my $t = shift @ARGV;
    if ($t eq "-") {
      select($r, undef, undef, undef);
    } else {
      my $n = select($r, undef, undef, $t + 0);
      exit 124 if $n == 0;
    }
    exec { $ARGV[0] } @ARGV
      or die "+wait-and-exec: exec $ARGV[0] failed: $!\n";
  ' -- $t $argv
end
