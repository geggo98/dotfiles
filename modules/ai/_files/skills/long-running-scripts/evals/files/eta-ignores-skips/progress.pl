#!/usr/bin/perl
# Process every item listed in a file; the result for item X is <outdir>/X.
# usage: ./progress.pl items.txt outdir
use strict;
use warnings;
use Time::HiRes qw(time sleep);

my ($list, $dir) = @ARGV;
open my $fh, '<', $list or die "$list: $!";
chomp(my @items = <$fh>);
my $N  = @items;
my $t0 = time;
my ($n, $done, $skip) = (0, 0, 0);
$| = 1;

for my $item (@items) {
    $n++;
    my $out = "$dir/$item";
    if (-s $out) {
        $skip++;
    } else {
        sleep 0.2;                       # the real work, about 0.2 s per item
        open my $o, '>', $out or die "$out: $!";
        print $o "ok\n";
        close $o;
        $done++;
    }
    my $elapsed = time - $t0;
    my $rate = $n / $elapsed;            # items per second
    my $eta  = ($N - $n) / $rate;
    printf "\r[%-40s] %d/%d %.0f/s ETA %.1fs",
        '#' x int(40 * $n / $N), $n, $N, $rate, $eta;
}
print "\n$done done, $skip skipped\n";
